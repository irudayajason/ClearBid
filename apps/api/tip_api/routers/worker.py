"""Job service and worker API (T-306, Document 03 section 11). Workers use a bearer token and never touch the database.

Attempt numbering: a job's attempt is the attempt it is on, starting at 1. Re-queueing after an expired lease or a
retryable failure increments it, up to max_attempts (3). Results are idempotent on (job_id, attempt); a result for
an older attempt is rejected with 409, so a stale worker cannot overwrite a newer one.
"""
import json

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text

from .. import library, packs, serialize as S, versions
from . import fastlane
from .review import carry_over
from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import WorkerPrincipal, current_worker

router = APIRouter(prefix="/worker")


def sort_library_document(c, cdr: dict) -> None:
    """D-018: once a company document is read, its first pages refine the category from its name and folder (unless a
    person set it) and give the expiry date a certificate states."""
    from .. import sorting
    d = one(c, """SELECT d.id, d.category_source, d.folder, v.filename FROM document_version v JOIN document d ON d.id = v.document_id
                  WHERE v.id = :v""", v=cdr["document_version_id"])
    if not d:
        return
    body = sorting.cdr_text(cdr)
    until = sorting.valid_to(body)
    if d["category_source"] != "user":
        cat, _ = sorting.classify(d["filename"], d["folder"], body)
        c.execute(text("UPDATE document SET category = :c, category_source = 'rules', valid_to = coalesce(:u, valid_to) WHERE id = :d"),
                  {"c": cat, "u": until, "d": d["id"]})
    elif until:
        c.execute(text("UPDATE document SET valid_to = :u WHERE id = :d"), {"u": until, "d": d["id"]})


def expire_leases(c):
    for j in rows(c, """UPDATE job SET state = CASE WHEN attempt < max_attempts THEN 'queued' ELSE 'failed' END,
                        attempt = CASE WHEN attempt < max_attempts THEN attempt + 1 ELSE attempt END,
                        error = CASE WHEN attempt < max_attempts THEN error ELSE CAST(:e AS jsonb) END,
                        lease_owner = NULL, lease_expires_at = NULL, updated_at = now()
                        WHERE state IN ('leased', 'running') AND lease_expires_at < now() RETURNING id, organization_id, state, attempt""",
                     e=json.dumps({"code": "E_LEASE_EXPIRED", "detail": "attempts exhausted"})):
        record(c, j["organization_id"], ("system", "lease-sweeper"), "job.lease_expired", "job", j["id"],
               after={"state": j["state"], "attempt": j["attempt"]})


@router.post("/jobs/lease")
def lease(body: dict, request: Request, w: WorkerPrincipal = Depends(current_worker)):
    caps = [c for c in body.get("capabilities", []) if c in w.capabilities] or w.capabilities
    with request.app.state.db.org(w.org_id) as c:
        expire_leases(c)
        j = one(c, """UPDATE job SET state = 'leased', lease_owner = :w, updated_at = now(),
                      lease_expires_at = now() + make_interval(secs => :s)
                      WHERE id = (SELECT id FROM job WHERE state = 'queued' AND job_type = ANY(:caps)
                                  ORDER BY (job_type = 'triage_document') DESC, created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *""",
                w=w.name, s=request.app.state.settings.lease_seconds, caps=caps)
        if not j:
            return Response(status_code=204)
        record(c, w.org_id, ("worker", w.name), "job.lease", "job", j["id"], after={"attempt": j["attempt"]})
    return S.job(j)


def _reclaim(c, job_id: str, w: WorkerPrincipal, seconds: int) -> None:
    """4 Dec 2026: a laptop that sleeps with the lid shut stops sending heartbeats, and its lease runs out. If nobody
    has swept the job away yet (it is still this worker's, nobody else leased it), the worker that wakes up keeps it
    instead of losing a long parse. Once another worker's call has swept the lease, the job is gone as before."""
    c.execute(text("""UPDATE job SET lease_expires_at = now() + make_interval(secs => :s) WHERE id::text = :i AND lease_owner = :w
                      AND state IN ('leased', 'running') AND lease_expires_at IS NOT NULL"""), {"s": seconds, "i": job_id, "w": w.name})


def _owned(c, job_id: str, w: WorkerPrincipal, seconds: int = 300) -> dict:
    j = one(c, "SELECT * FROM job WHERE id::text = :i FOR UPDATE", i=job_id)
    if not j:
        raise ApiError(404, "E_NOT_FOUND", "Job not found")
    if j["state"] not in ("leased", "running") or j["lease_owner"] != w.name or j["lease_expires_at"] is None:
        raise ApiError(410, "E_LEASE_EXPIRED", "This worker no longer holds the lease")
    _reclaim(c, job_id, w, seconds)          # still ours and not swept: carry on
    return j


@router.get("/document-versions/{version_id}/content")
def document_content(version_id: str, request: Request, w: WorkerPrincipal = Depends(current_worker)):
    """Contract 1.1.0 (D-001): bytes only for a version listed in a job this worker currently leases."""
    with request.app.state.db.org(w.org_id) as c:
        expire_leases(c)
        v = one(c, "SELECT storage_key, mime_type, sha256 FROM document_version WHERE id::text = :v", v=version_id)
        if not v:     # unknown, malformed, or another organisation's: RLS hides it
            raise ApiError(404, "E_NOT_FOUND", "Document version not found")
        held = one(c, """SELECT 1 FROM job WHERE state IN ('leased', 'running') AND lease_owner = :w AND lease_expires_at > now()
                         AND input -> 'document_version_ids' ? :v LIMIT 1""", w=w.name, v=version_id)
    if not held:
        raise ApiError(410, "E_LEASE_EXPIRED", "This worker holds no current lease on a job that needs this document")
    return FileResponse(request.app.state.files.path(v["storage_key"]), media_type=v["mime_type"],
                        headers={"X-Content-SHA256": v["sha256"]})


@router.get("/document-versions/{version_id}/canonical")
def document_canonical(version_id: str, request: Request, w: WorkerPrincipal = Depends(current_worker)):
    """Contract 1.5.0 (D-005): the latest stored parse, under the same lease rule as /content."""
    with request.app.state.db.org(w.org_id) as c:
        expire_leases(c)
        if not one(c, "SELECT 1 AS ok FROM document_version WHERE id::text = :v", v=version_id):
            raise ApiError(404, "E_NOT_FOUND", "Document version not found")
        held = one(c, """SELECT 1 FROM job WHERE state IN ('leased', 'running') AND lease_owner = :w AND lease_expires_at > now()
                         AND input -> 'document_version_ids' ? :v LIMIT 1""", w=w.name, v=version_id)
        if not held:
            raise ApiError(410, "E_LEASE_EXPIRED", "This worker holds no current lease on a job that needs this document")
        r = one(c, "SELECT payload FROM canonical_document WHERE document_version_id::text = :v ORDER BY created_at DESC LIMIT 1", v=version_id)
    if not r:
        raise ApiError(404, "E_NOT_FOUND", "This document version has not been parsed yet")
    return r["payload"]


@router.post("/jobs/{job_id}/heartbeat", status_code=204)
def heartbeat(job_id: str, body: dict, request: Request, w: WorkerPrincipal = Depends(current_worker)):
    errs = request.app.state.contracts.errors("processing-status", body)
    if errs or body.get("job_id") != job_id:
        raise ApiError(422, "E_SCHEMA_INVALID", "Heartbeat does not match processing-status", errors=errs)
    with request.app.state.db.org(w.org_id) as c:
        _reclaim(c, job_id, w, request.app.state.settings.lease_seconds)     # before the sweep: a worker back from sleep
        expire_leases(c)
        _owned(c, job_id, w)
        c.execute(text("""UPDATE job SET started_at = CASE WHEN state = 'leased' THEN now() ELSE started_at END, finished_at = NULL,
                          state = 'running', stage = :st, progress = :p, message = :m, updated_at = now(),
                          lease_expires_at = now() + make_interval(secs => :s) WHERE id::text = :i"""),
                  {"st": body["stage"], "p": body["progress"], "m": body.get("message"), "s": request.app.state.settings.lease_seconds, "i": job_id})


@router.put("/jobs/{job_id}/checkpoint", status_code=204)
def checkpoint(job_id: str, body: dict, request: Request, w: WorkerPrincipal = Depends(current_worker)):
    encoded = json.dumps(body)
    if len(encoded) > 1_000_000:
        raise ApiError(413, "E_TOO_LARGE", "Checkpoint over 1 MB")
    with request.app.state.db.org(w.org_id) as c:
        j = _owned(c, job_id, w, request.app.state.settings.lease_seconds)
        if j["job_type"] == "map_compliance" and "_map_batch" in body:
            batch = body["_map_batch"]
            previous = j["checkpoint"] or {}
            asked = set(j["input"].get("requirement_ids") or [])
            if (body.get("_attempt") != j["attempt"] or
                    previous.get("_run_id", body.get("_run_id")) != body.get("_run_id")):
                raise ApiError(409, "E_CONFLICT_STATE", "Checkpoint belongs to a different mapping attempt or run")
            if not isinstance(batch, dict) or not batch.keys() <= asked or not body.get("_run_id"):
                raise ApiError(422, "E_SCHEMA_INVALID", "Checkpoint contains unexpected mapping items")
            encoded = json.dumps({**previous, **batch, "_run_id": body["_run_id"]})
            if len(encoded) > 32_000_000:
                raise ApiError(413, "E_TOO_LARGE", "Stored mapping checkpoint over 32 MB")
        c.execute(text("UPDATE job SET checkpoint = CAST(:cp AS jsonb), updated_at = now() WHERE id::text = :i"),
                  {"cp": encoded, "i": job_id})


@router.post("/jobs/{job_id}/result", status_code=202)
def result(job_id: str, body: dict, request: Request, w: WorkerPrincipal = Depends(current_worker)):
    st = request.app.state
    errs = st.contracts.errors("job-result", body)
    if errs:
        raise ApiError(422, "E_SCHEMA_INVALID", "Result does not match job-result v1", errors=errs)
    if body["job_id"] != job_id or body["manifest"]["job_id"] != job_id:
        raise ApiError(422, "E_SCHEMA_INVALID", "job_id in body and manifest must match the path")
    with st.db.org(w.org_id) as c:
        j = one(c, "SELECT * FROM job WHERE id::text = :i FOR UPDATE", i=job_id)
        if not j:
            raise ApiError(404, "E_NOT_FOUND", "Job not found")
        prior = one(c, "SELECT outcome FROM job_result WHERE job_id = :i AND attempt = :a", i=j["id"], a=body["attempt"])
        if prior:   # replay of an accepted result: same answer, no second write
            return JSONResponse({"job_id": job_id, "attempt": body["attempt"], "outcome": prior["outcome"], "replayed": True}, status_code=202)
        if body["attempt"] != j["attempt"]:
            raise ApiError(409, "E_CONFLICT_STATE", "Result is for an older attempt and was discarded")
        _owned(c, job_id, w)
        if body["outcome"] == "succeeded":
            _apply(c, j, body)
            state, err = "succeeded", None
        else:
            err = body.get("error") or {"code": "E_INTERNAL", "retryable": True}
            retry = err.get("retryable", False) and j["attempt"] < j["max_attempts"]
            state = "queued" if retry else "failed"
        msg = str((err or {}).get("detail") or "")[:300] or None
        if state == "succeeded" and j["job_type"] == "map_compliance":
            metrics = body["manifest"].get("metrics", {})
            if metrics.get("model_available") is False:
                msg = "No local compliance model was available. Rules and document search completed. Review the suggested passages."
        c.execute(text("INSERT INTO job_result (job_id, attempt, organization_id, outcome, payload) VALUES (:i, :a, :o, :oc, CAST(:p AS jsonb))"),
                  {"i": j["id"], "a": body["attempt"], "o": w.org_id, "oc": body["outcome"], "p": json.dumps(body)})
        c.execute(text("""UPDATE job SET state = :s, attempt = CASE WHEN :s = 'queued' THEN attempt + 1 ELSE attempt END,
                          error = CAST(:e AS jsonb), progress = CASE WHEN :s = 'succeeded' THEN 1 ELSE progress END,
                          stage = CASE WHEN :s = 'succeeded' THEN 'done' WHEN :s = 'failed' THEN 'failed' ELSE stage END,
                          message = CASE WHEN :s IN ('failed','succeeded') THEN :msg ELSE message END,
                          finished_at = CASE WHEN :s IN ('succeeded', 'failed') THEN now() ELSE NULL END,
                          lease_owner = NULL, lease_expires_at = NULL, updated_at = now() WHERE id = :i"""),
                  {"s": state, "e": json.dumps(err) if err else None, "i": j["id"],
                   "msg": msg})
        if state == "succeeded":
            _queue_reconcile(c, j, w)
        if j["tender_id"] and not one(c, "SELECT 1 FROM job WHERE tender_id = :t AND state IN ('queued','leased','running')", t=j["tender_id"]):
            if one(c, "SELECT 1 FROM job WHERE tender_id = :t AND state = 'succeeded'", t=j["tender_id"]):
                c.execute(text("UPDATE tender SET state = 'analysis_ready', row_version = row_version + 1 WHERE id = :t AND state = 'processing'"),
                          {"t": j["tender_id"]})
        record(c, w.org_id, ("worker", w.name), "job.result", "job", j["id"],
               after={"attempt": body["attempt"], "outcome": body["outcome"], "state": state,
                      "error_code": err.get("code") if err else None,
                      "counts": {k: len(body.get(k) or []) for k in ("requirements", "conflicts", "compliance_results", "checklist", "amendments")}})
    return {"job_id": job_id, "attempt": body["attempt"], "outcome": body["outcome"], "state": state}


def _signature(cf: dict) -> tuple:
    return cf["attribute"], tuple(sorted(str(v["value"]) for v in cf["values"]))


def _apply_conflicts(c, j: dict, new: list[dict], run_id: str) -> None:
    """D-006: a newer check replaces the open conflicts of an older one. A conflict already on record with the same
    values keeps its row, status and resolution; open ones the new check no longer finds are superseded, never deleted."""
    current = rows(c, "SELECT id, status, payload FROM conflict WHERE tender_id = :t AND NOT is_superseded", t=j["tender_id"])
    known = {_signature(r["payload"]): r for r in current}
    keep = set()
    for cf in new:
        if cf["tender_id"] != str(j["tender_id"]):
            raise ApiError(422, "E_SCHEMA_INVALID", "Conflict belongs to another tender")
        _visible_versions(c, {v["source"]["document_version_id"] for v in cf["values"]})
        hit = known.get(_signature(cf))
        if hit:
            keep.add(hit["id"])
            continue
        c.execute(text("""INSERT INTO conflict (id, organization_id, tender_id, attribute, severity, status, payload, run_id)
                          VALUES (:id, :o, :t, :a, :s, :st, CAST(:p AS jsonb), :r)"""),
                  {"id": cf["conflict_id"], "o": j["organization_id"], "t": cf["tender_id"], "a": cf["attribute"], "s": cf["severity"],
                   "st": cf["status"], "p": json.dumps(cf), "r": run_id})
    stale = [str(r["id"]) for r in current if r["id"] not in keep and r["status"] == "open"]
    if stale:
        c.execute(text("UPDATE conflict SET is_superseded = true WHERE id = ANY(CAST(:ids AS uuid[]))"), {"ids": stale})


def _checklist_key(it: dict) -> tuple:
    norm = lambda s: " ".join(str(s or "").lower().split())                       # noqa: E731
    return it["group"], norm(it["name"]), norm(it.get("for_requirement"))


def _apply_checklist(c, j: dict, items: list[dict], run_id: str, allowed: set[str]) -> None:
    """D-007: a newer run on a document version supersedes that version's checklist; status, owner and note carry over
    to the item with the same group and name. Rows are never deleted."""
    versions = {it["sources"][0]["document_version_id"] for it in items}
    if allowed and versions - allowed:
        raise ApiError(422, "E_SCHEMA_INVALID", "Checklist cites a document version this job did not process")
    _visible_versions(c, versions | {s["document_version_id"] for it in items for s in it["sources"]})
    scope = list(allowed or versions)
    old = rows(c, """SELECT * FROM checklist_item WHERE tender_id = :t AND NOT is_superseded
                     AND document_version_id = ANY(CAST(:v AS uuid[]))""", t=j["tender_id"], v=scope) if scope else []
    kept = {(r["grp"], " ".join((r["name"] or "").lower().split()), " ".join((r["for_requirement"] or "").lower().split())): r for r in old}
    if old:
        c.execute(text("UPDATE checklist_item SET is_superseded = true WHERE id = ANY(CAST(:ids AS uuid[]))"),
                  {"ids": [str(r["id"]) for r in old]})
    for it in items:
        if it["tender_id"] != str(j["tender_id"]):
            raise ApiError(422, "E_SCHEMA_INVALID", "Checklist item belongs to another tender")
        prev = kept.get(_checklist_key(it))
        c.execute(text("""INSERT INTO checklist_item (id, organization_id, tender_id, document_version_id, grp, name, serial, form_ref,
                          for_requirement, status, owner, note, order_key, payload, run_id, updated_by, updated_at)
                          VALUES (:id, :o, :t, :v, :g, :n, :s, :f, :fr, :st, :ow, :nt, :ok, CAST(:p AS jsonb), :r, :ub, :ua)"""),
                  {"id": it["checklist_item_id"], "o": j["organization_id"], "t": it["tender_id"],
                   "v": it["sources"][0]["document_version_id"], "g": it["group"], "n": it["name"], "s": it.get("serial"),
                   "f": it.get("form_ref"), "fr": it.get("for_requirement"),
                   "st": prev["status"] if prev else "pending", "ow": prev["owner"] if prev else None, "nt": prev["note"] if prev else None,
                   "ok": it.get("order_key"), "p": json.dumps(it), "r": run_id,
                   "ub": prev["updated_by"] if prev else None, "ua": prev["updated_at"] if prev else None})


def _fill_dates(c, j: dict, reqs: list[dict]) -> None:
    """D-006: the GeM bid's closing and opening times fill the tender's empty dates; a value a person set is kept."""
    col = {"gem.bid_end": "submission_at", "gem.bid_opening": "opening_at"}
    for r in reqs:
        n = r.get("normalized") or {}
        if r.get("attribute") in col and n.get("value"):
            c.execute(text(f"UPDATE tender SET {col[r['attribute']]} = CAST(:v AS timestamp) AT TIME ZONE 'Asia/Kolkata', "
                           f"row_version = row_version + 1 WHERE id = :t AND {col[r['attribute']]} IS NULL"),
                      {"v": str(n["value"]), "t": j["tender_id"]})


def _queue_reconcile(c, j: dict, w: WorkerPrincipal) -> None:
    """D-006: after the last parse of a tender with two or more parsed documents, compare them, if this worker can."""
    if j["job_type"] != "parse_document" or not j["tender_id"]:
        return
    if one(c, "SELECT 1 FROM job WHERE tender_id = :t AND state IN ('queued','leased','running')", t=j["tender_id"]):
        return
    if "reconcile_requirements" not in w.capabilities:   # the worker table is not readable by the app role
        return
    ids = [str(r["id"]) for r in rows(c, """SELECT DISTINCT v.id FROM document_version v JOIN document d ON d.id = v.document_id
                                            JOIN canonical_document cd ON cd.document_version_id = v.id
                                            WHERE d.tender_id = :t""", t=j["tender_id"])]
    if len(ids) < 2:
        return
    inp, pack_version = packs.stamp(c, {"document_version_ids": sorted(ids)})
    q = one(c, """INSERT INTO job (organization_id, tender_id, job_type, attempt, input, idempotency_key, pack_version)
                  VALUES (:o, :t, 'reconcile_requirements', 1, CAST(:i AS jsonb), :k, :pv) RETURNING id""",
            o=j["organization_id"], t=j["tender_id"], i=json.dumps(inp), pv=pack_version,
            k=f"reconcile-{j['tender_id']}-{j['id']}-{j['attempt']}")
    record(c, str(j["organization_id"]), ("worker", w.name), "job.queue", "job", q["id"],
           after={"job_type": "reconcile_requirements", "after_job": str(j["id"])})


def _visible_versions(c, ids: set[str]) -> None:
    """Foreign keys are checked without RLS, so cross-organisation references must be rejected explicitly."""
    if not ids:
        return
    seen = {str(r["id"]) for r in rows(c, "SELECT id FROM document_version WHERE id = ANY(CAST(:ids AS uuid[]))", ids=list(ids))}
    if ids - seen:
        raise ApiError(422, "E_SCHEMA_INVALID", "Result cites document versions that do not exist in this organisation")


def _apply(c, j: dict, body: dict):
    run_id = body["manifest"]["run_id"]
    allowed = set(j["input"].get("document_version_ids", []))
    cdr = body.get("canonical_document")
    if cdr:
        if allowed and cdr["document_version_id"] not in allowed:
            raise ApiError(422, "E_SCHEMA_INVALID", "CDR is for a document version this job did not process")
        _visible_versions(c, {cdr["document_version_id"]})
        c.execute(text("""INSERT INTO canonical_document (organization_id, document_version_id, schema_version, parser_name, parser_version,
                          payload, coverage, run_id) VALUES (:o, :v, :sv, :pn, :pv, CAST(:p AS jsonb), CAST(:cv AS jsonb), :r)
                          ON CONFLICT (document_version_id, parser_name, parser_version) DO NOTHING"""),
                  {"o": j["organization_id"], "v": cdr["document_version_id"], "sv": cdr["schema_version"], "pn": cdr["parser"]["name"],
                   "pv": cdr["parser"]["version"], "p": json.dumps(cdr), "cv": json.dumps(cdr["coverage"]), "r": run_id})
        # D-012: company and product documents are indexed for search; D-018: tender documents too (search, questions).
        library.index(c, str(j["organization_id"]), cdr)
        if library.is_library(c, cdr["document_version_id"]):
            sort_library_document(c, cdr)
    if body.get("document_summary"):                              # D-016: the upload fast lane
        fastlane.apply_summary(c, j, body["document_summary"], run_id, allowed)
    reqs = body.get("requirements") or []
    _visible_versions(c, {s["document_version_id"] for r in reqs for s in r["sources"]})
    prev = []
    if "requirements" in body and allowed:
        # A newer run on the same document version supersedes items from earlier runs. Rows are kept, never deleted.
        prev = [r["run"] for r in rows(c, """SELECT r.payload->'manifest'->>'run_id' AS run FROM job_result r JOIN job j ON j.id = r.job_id
                     WHERE r.outcome = 'succeeded' AND j.input->'document_version_ids' ?| CAST(:v AS text[])
                     AND r.payload ? 'requirements'""", v=list(allowed))]
        if prev:
            c.execute(text("UPDATE requirement SET is_superseded = true WHERE tender_id = :t AND NOT is_superseded AND run_id::text = ANY(:p)"),
                      {"t": j["tender_id"], "p": prev})
    for r in reqs:
        if r["tender_id"] != str(j["tender_id"]):
            raise ApiError(422, "E_SCHEMA_INVALID", "Requirement belongs to another tender")
        c.execute(text("""INSERT INTO requirement (id, organization_id, tender_id, category, subcategory, attribute, text, normalized, modality,
                          disqualifying, marks, proof_required, response_scheme, order_key, confidence, needs_review, review_status, run_id, found_by,
                          document_version_id)
                          VALUES (:id, :o, :t, :c, :sc, :a, :tx, CAST(:n AS jsonb), :m, :d, :mk, CAST(:pr AS jsonb), :rs, :ok, :cf, :nr, 'pending', :run,
                                  CAST(:fb AS jsonb), :dv)"""),
                  {"id": r["requirement_id"], "o": j["organization_id"], "t": r["tender_id"], "c": r["category"], "sc": r.get("subcategory"),
                   "a": r.get("attribute"), "tx": r["text"], "n": json.dumps(r.get("normalized")), "m": r["modality"],
                   "d": r.get("disqualifying", False), "mk": r.get("marks"), "pr": json.dumps(r.get("proof_required", [])),
                   "rs": r.get("response_scheme"), "ok": r.get("order_key"), "cf": r["confidence"], "nr": r.get("needs_review", True), "run": run_id,
                   "fb": json.dumps(r["found_by"]) if r.get("found_by") else None,
                   "dv": r["sources"][0]["document_version_id"] if r["sources"] else (next(iter(allowed)) if len(allowed) == 1 else None)})
        for s in r["sources"]:
            c.execute(text("""INSERT INTO evidence_ref (organization_id, owner_type, owner_id, document_version_id, page, bbox, block_id, table_id,
                              row_no, quote, verification) VALUES (:o, 'requirement', :r, :v, :p, CAST(:b AS jsonb), :bl, :tb, :rw, :q, :ver)"""),
                      {"o": j["organization_id"], "r": r["requirement_id"], "v": s["document_version_id"], "p": s["page"],
                       "b": json.dumps(s.get("bbox")), "bl": s.get("block_id"), "tb": s.get("table_id"), "rw": s.get("row"),
                       "q": s["quote"], "ver": s["verification"]})
    carry_over(c, j["tender_id"], prev, reqs, str(j["organization_id"]))
    _fill_dates(c, j, reqs)
    if "conflicts" in body:
        _apply_conflicts(c, j, body["conflicts"] or [], run_id)
    if "checklist" in body:
        _apply_checklist(c, j, body["checklist"] or [], run_id, allowed)
    if "amendments" in body:
        _apply_amendments(c, j, body["amendments"] or [], run_id, allowed)
    if "compliance_results" in body and j["job_type"] == "map_compliance":
        _apply_compliance(c, j, body["compliance_results"] or [], run_id)
    if j["job_type"] == "evaluate_pack":
        from .improve import apply_gate                     # D-014: the gate of the pack this job evaluated
        apply_gate(c, j, body)
    if j["tender_id"] and (cdr or "requirements" in body or "checklist" in body or "amendments" in body):
        versions.settle_versions(c, str(j["tender_id"]))          # D-010: the latest parsed version is current
        versions.relink(c, str(j["tender_id"]), str(j["organization_id"]))


VERIFIED = ("verbatim", "normalized", "ocr_fuzzy", "human")


def _apply_compliance(c, j: dict, results: list[dict], run_id: str) -> None:
    """D-012: one result per requirement of the job, for the job's subject. Compliant needs a verified quote. A newer run
    supersedes the previous result for the same requirement and subject; a review carries over when the status and the
    first quote are unchanged."""
    opts = (j["input"] or {}).get("options") or {}
    asked = {it["requirement_id"] for it in opts.get("items") or []}
    subject = opts.get("subject") or {}
    for r in results:
        if r["requirement_id"] not in asked:
            raise ApiError(422, "E_SCHEMA_INVALID", "Result for a requirement this job did not ask about")
        if r["subject"]["type"] != subject.get("type") or r["subject"]["id"] != subject.get("id"):
            raise ApiError(422, "E_SCHEMA_INVALID", "Result for a different subject")
        if r["status"] == "compliant" and not any(e["verification"] in VERIFIED for e in r["evidence"]):
            raise ApiError(422, "E_SCHEMA_INVALID", "Compliant without a verified quote")
    _visible_versions(c, {e["document_version_id"] for r in results for e in r["evidence"]})
    ids = [r["requirement_id"] for r in results]
    old = rows(c, """SELECT r.*, (SELECT e.quote FROM evidence_ref e WHERE e.owner_type = 'compliance_result' AND e.owner_id = r.id ORDER BY e.id LIMIT 1) AS q
                     FROM compliance_result r WHERE r.tender_id = :t AND NOT r.is_superseded AND r.subject_id = :s
                     AND r.requirement_id = ANY(CAST(:ids AS uuid[]))""", t=j["tender_id"], s=subject.get("id"), ids=ids) if ids else []
    prev = {str(o["requirement_id"]): o for o in old}
    if old:
        c.execute(text("UPDATE compliance_result SET is_superseded = true WHERE id = ANY(CAST(:ids AS uuid[]))"), {"ids": [str(o["id"]) for o in old]})
    for r in results:
        o = prev.get(r["requirement_id"])
        q = r["evidence"][0]["quote"] if r["evidence"] else None
        keep = o and o["review_status"] in ("approved", "corrected") and o["status"] == r["status"] and o["q"] == q
        c.execute(text("""INSERT INTO compliance_result (id, organization_id, tender_id, requirement_id, subject_type, subject_id, status, response_code,
                          remark, reasoning, confidence, needs_review, review_status, reviewed_value, reviewed_by, reviewed_at, oem_state,
                          oem_document_version_id, oem_note, run_id)
                          VALUES (:id, :o, :t, :rq, :st, :sid, :s, :rc, :rm, :rs, :cf, :nr, :rv, CAST(:rvv AS jsonb), :rb, :ra, :oem, :oemd, :oemn, :run)"""),
                  {"id": r["result_id"], "o": j["organization_id"], "t": j["tender_id"], "rq": r["requirement_id"], "st": r["subject"]["type"],
                   "sid": r["subject"]["id"], "s": r["status"], "rc": r.get("response_code"), "rm": r.get("remark_draft") or "",
                   "rs": r.get("reasoning"), "cf": r["confidence"], "nr": not keep, "rv": o["review_status"] if keep else "pending",
                   "rvv": json.dumps(o["reviewed_value"]) if keep and o["reviewed_value"] is not None else None,
                   "rb": o["reviewed_by"] if keep else None, "ra": o["reviewed_at"] if keep else None,
                   "oem": o["oem_state"] if o else "none", "oemd": o["oem_document_version_id"] if o else None, "oemn": o["oem_note"] if o else None,
                   "run": run_id})
        for e in r["evidence"]:
            c.execute(text("""INSERT INTO evidence_ref (organization_id, owner_type, owner_id, document_version_id, page, bbox, block_id, table_id,
                              row_no, quote, verification) VALUES (:o, 'compliance_result', :r, :v, :p, CAST(:b AS jsonb), :bl, :tb, :rw, :q, :ver)"""),
                      {"o": j["organization_id"], "r": r["result_id"], "v": e["document_version_id"], "p": e["page"], "b": json.dumps(e.get("bbox")),
                       "bl": e.get("block_id"), "tb": e.get("table_id"), "rw": e.get("row"), "q": e["quote"], "ver": e["verification"]})


def _amendment_key(a: dict) -> tuple:
    return a["kind"], (a.get("refers_to") or {}).get("clause"), " ".join(a["amended_text"].lower().split())[:200]


def _apply_amendments(c, j: dict, items: list[dict], run_id: str, allowed: set[str]) -> None:
    """D-010: a newer run on a corrigendum supersedes its amendments; status and note carry over to the same amendment."""
    versions_cited = {a["document_version_id"] for a in items}
    if allowed and versions_cited - allowed:
        raise ApiError(422, "E_SCHEMA_INVALID", "Amendment cites a document version this job did not process")
    _visible_versions(c, versions_cited | {s["document_version_id"] for a in items for s in a["sources"]})
    scope = list(allowed or versions_cited)
    old = rows(c, """SELECT * FROM amendment WHERE tender_id = :t AND NOT is_superseded
                     AND document_version_id = ANY(CAST(:v AS uuid[]))""", t=j["tender_id"], v=scope) if scope else []
    kept = {_amendment_key(r["payload"]): r for r in old}
    if old:
        c.execute(text("UPDATE amendment SET is_superseded = true WHERE id = ANY(CAST(:ids AS uuid[]))"), {"ids": [str(r["id"]) for r in old]})
    for a in items:
        if a["tender_id"] != str(j["tender_id"]):
            raise ApiError(422, "E_SCHEMA_INVALID", "Amendment belongs to another tender")
        prev = kept.get(_amendment_key(a))
        payload = {k: v for k, v in a.items() if k not in ("status", "note", "affected", "row_version")}
        c.execute(text("""INSERT INTO amendment (id, organization_id, tender_id, document_version_id, kind, payload, status, note,
                          acknowledged_by, acknowledged_at, run_id) VALUES (:id, :o, :t, :v, :k, CAST(:p AS jsonb), :s, :n, :ab, :aa, :r)"""),
                  {"id": a["amendment_id"], "o": j["organization_id"], "t": a["tender_id"], "v": a["document_version_id"], "k": a["kind"],
                   "p": json.dumps(payload), "s": prev["status"] if prev else "open", "n": prev["note"] if prev else None,
                   "ab": prev["acknowledged_by"] if prev else None, "aa": prev["acknowledged_at"] if prev else None, "r": run_id})
