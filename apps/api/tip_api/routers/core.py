"""Identity, tender, document, analysis and requirement endpoints (T-302, T-303). Session cookie auth."""
import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, Header, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from .. import packs, serialize as S
from ..audit import record, verify_chain
from ..db import one, rows
from ..errors import ApiError
from ..security import SESSION_COOKIE, Principal, current_user, current_user_any, hash_password, new_token, permission, token_hash, verify_password
from ..mailer import mask_email
from ..sms import mask
from ..storage import sniff
from .auth import after_password, two_step_on

router = APIRouter()
JOB_TYPES = {"parse_document", "extract_requirements", "reconcile_requirements", "assess_eligibility", "index_documents",
             "map_compliance", "generate_checklist"}          # evaluate_pack (D-014) is queued only by POST /packs/{id}/evaluate
DOC_TYPES = {"bid_document", "rfp", "annexure", "prebid_reply", "corrigendum", "commercial_template", "product_document",
             "company_document", "oem_confirmation", "other"}
# A dummy hash so unknown emails take as long as wrong passwords.
_DUMMY = hash_password("timing-equaliser")


class Login(BaseModel):
    email: str
    password: str


@router.post("/auth/login", status_code=204)
def login(body: Login, request: Request, response: Response):
    db = request.app.state.db
    limiter, address = request.app.state.login_limiter, request.client.host if request.client else "unknown"
    limiter.check(address, body.email)                       # D-015: 429 after repeated failures
    with db.anon() as c:
        u = one(c, "SELECT * FROM auth_user_by_email(:e)", e=body.email)
    if not verify_password(u["password_hash"] if u else _DUMMY, body.password) or not u or not u["is_active"]:
        limiter.failed(address, body.email)
        raise ApiError(401, "E_UNAUTHENTICATED", "Email or password is wrong")
    limiter.succeeded(address, body.email)
    # D-017: a verified mobile number means a one-time code before the session (200 with next = "otp");
    # without one the session starts (204), limited to the two-step set-up when TIP_MFA_REQUIRED=1 (200, next = "enroll").
    with db.org(u["organization_id"]) as c:
        return after_password(c, request, str(u["id"]), str(u["organization_id"]))


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with request.app.state.db.anon() as c:
            c.execute(text("DELETE FROM user_session WHERE token_hash = :h"), {"h": token_hash(token)})
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/users/me")
def me(request: Request, p: Principal = Depends(current_user_any)):
    with request.app.state.db.org(p.org_id) as c:
        u = one(c, """SELECT email, phone, phone_verified_at, email_verified_at, google_sub IS NOT NULL AS google
                       FROM app_user WHERE id = :u""", u=p.user_id)
    s = request.app.state.settings
    required = s.mfa_required
    on = two_step_on(s, u)
    hint = (mask_email(u["email"]) if s.otp_channel == "email" else mask(u["phone"])) if on else None
    return {"user_id": p.user_id, "display_name": p.display_name, "roles": p.roles, "permissions": p.permissions if p.mfa_passed or not required else [],
            "email": u["email"], "google_linked": u["google"], "email_verified": bool(u["email_verified_at"]),
            "two_step": {"enabled": on, "required": required, "pending": required and not p.mfa_passed,
                         "channel": s.otp_channel, "phone_hint": hint}}


class TenderIn(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    reference: str | None = Field(default=None, max_length=200)
    buyer: str | None = Field(default=None, max_length=300)
    portal: str = Field(default="other", pattern="^(gem|buyer_site|other)$")
    prebid_at: datetime | None = None
    submission_at: datetime | None = None
    opening_at: datetime | None = None
    title_auto: bool = False             # D-016: a placeholder title the GeM bid's own title may replace


@router.get("/tenders")
def list_tenders(request: Request, cursor: str | None = None, limit: int = 50, state: str | None = None,
                 include_archived: bool = False, q: str | None = None, p: Principal = Depends(permission("tender.view"))):
    limit = max(1, min(limit, 200))
    q = (q or "").strip()[:200] or None
    with request.app.state.db.org(p.org_id) as c:
        rs = rows(c, """SELECT * FROM tender WHERE (CAST(:s AS text) IS NULL OR state = :s) AND (:arch OR archived_at IS NULL OR CAST(:q AS text) IS NOT NULL)
                        AND (CAST(:q AS text) IS NULL OR title ILIKE '%' || :q || '%' OR reference ILIKE '%' || :q || '%' OR buyer ILIKE '%' || :q || '%')
                        AND (CAST(:cur AS text) IS NULL OR (created_at, id::text) < (SELECT created_at, id::text FROM tender WHERE id::text = :cur))
                        ORDER BY created_at DESC, id::text DESC LIMIT :l""", s=state, cur=cursor, l=limit + 1, arch=include_archived, q=q)
    items = [S.tender(r) for r in rs[:limit]]
    return {"items": items, "next_cursor": items[-1]["tender_id"] if len(rs) > limit else None}


@router.post("/tenders", status_code=201)
def create_tender(body: TenderIn, request: Request, p: Principal = Depends(permission("tender.create"))):
    with request.app.state.db.org(p.org_id) as c:
        if body.reference and one(c, "SELECT 1 FROM tender WHERE reference = :r", r=body.reference):
            raise ApiError(409, "E_CONFLICT_STATE", "A tender with this reference already exists")
        r = one(c, """INSERT INTO tender (organization_id, reference, title, buyer, portal, prebid_at, submission_at, opening_at, created_by,
                      title_auto) VALUES (:o, :ref, :t, :b, :po, :pb, :sa, :oa, :u, :ta) RETURNING *""",
                o=p.org_id, ref=body.reference, t=body.title, b=body.buyer, po=body.portal, pb=body.prebid_at,
                sa=body.submission_at, oa=body.opening_at, u=p.user_id, ta=body.title_auto)
        out = S.tender(r)
        record(c, p.org_id, ("user", p.user_id), "tender.create", "tender", r["id"], after=out, trace_id=request.state.trace_id)
    return out


CLOSED = {"won", "lost", "withdrawn", "cancelled", "no_go"}      # D-013 (FR-21): read-only states


def assert_open(t: dict):
    """D-013: a closed or purged tender is read-only. Lifecycle moves (reopening a no-go) are checked by the workflow."""
    if t.get("purged_at"):
        raise ApiError(409, "E_CONFLICT_STATE", "This tender's files were deleted under the retention policy; it is read-only")
    if t["state"] in CLOSED:
        raise ApiError(409, "E_CONFLICT_STATE", f"This tender is closed ({t['state'].replace('_', '-')}) and read-only")


def _tender(c, tender_id: str) -> dict:
    try:
        uuid.UUID(tender_id)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Tender not found")
    r = one(c, "SELECT * FROM tender WHERE id = :i", i=tender_id)
    if not r:   # also the answer for another organisation's tender: RLS hides it
        raise ApiError(404, "E_NOT_FOUND", "Tender not found")
    return r


@router.get("/tenders/{tender_id}")
def get_tender(tender_id: str, request: Request, response: Response, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        r = _tender(c, tender_id)
    response.headers["ETag"] = str(r["row_version"])
    return S.tender(r)


class ArchiveIn(BaseModel):
    archived: bool


@router.post("/tenders/{tender_id}/archive")
def archive_tender(tender_id: str, body: ArchiveIn, request: Request, p: Principal = Depends(permission("tender.create"))):
    """1.6.0, D-006: hide a tender from the lists (test runs, old bids). Reversible; nothing is deleted."""
    with request.app.state.db.org(p.org_id) as c:
        before = S.tender(_tender(c, tender_id))
        r = one(c, """UPDATE tender SET archived_at = CASE WHEN :a THEN coalesce(archived_at, now()) ELSE NULL END,
                      row_version = row_version + 1 WHERE id = :t RETURNING *""", a=body.archived, t=tender_id)
        out = S.tender(r)
        record(c, p.org_id, ("user", p.user_id), "tender.archive" if body.archived else "tender.unarchive", "tender", r["id"],
               before={"archived_at": before["archived_at"]}, after={"archived_at": out["archived_at"]}, trace_id=request.state.trace_id)
    return out


def _conflict(r: dict) -> dict:
    out = dict(r["payload"])
    out.update(status=r["status"], resolution=out.get("resolution"))
    return out


@router.get("/tenders/{tender_id}/conflicts")
def list_conflicts(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    """Current conflicts between the tender's documents (D-006), most severe first."""
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        cs = rows(c, """SELECT * FROM conflict WHERE tender_id = :t AND NOT is_superseded
                        ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'major' THEN 1 ELSE 2 END, created_at""", t=tender_id)
    return [_conflict(r) for r in cs]


@router.get("/tenders/{tender_id}/conflict-checks")
def conflict_checks(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    """1.6.0, D-006: what the latest document comparison looked at, agreeing or not, and when it ran."""
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        last = one(c, """SELECT r.payload->'manifest'->'metrics' AS m, r.received_at AS created_at FROM job_result r JOIN job j ON j.id = r.job_id
                         WHERE j.tender_id = :t AND j.job_type = 'reconcile_requirements' AND r.outcome = 'succeeded'
                         ORDER BY r.received_at DESC LIMIT 1""", t=tender_id)
    return {"checks": (last["m"] or {}).get("checks", []) if last else [], "checked_at": last["created_at"].isoformat() if last else None}


class ResolutionIn(BaseModel):
    resolution: str = Field(max_length=2000)
    status: str = "resolved"


@router.post("/conflicts/{conflict_id}/resolve")
def resolve_conflict(conflict_id: str, body: ResolutionIn, request: Request, p: Principal = Depends(permission("conflict.resolve"))):
    """1.6.0, D-006: mark a conflict resolved, raised as a pre-bid query, or open again. Audited."""
    if body.status not in ("open", "resolved", "raised_prebid"):
        raise ApiError(422, "E_VALIDATION", "Unknown status", errors=[{"loc": ["status"], "msg": "open, resolved or raised_prebid"}])
    if body.status != "open" and not (body.resolution or "").strip():
        raise ApiError(422, "E_VALIDATION", "Say how it was resolved", errors=[{"loc": ["resolution"], "msg": "required"}])
    try:
        uuid.UUID(conflict_id)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Conflict not found")
    with request.app.state.db.org(p.org_id) as c:
        r = one(c, "SELECT * FROM conflict WHERE id = :i", i=conflict_id)
        if not r:
            raise ApiError(404, "E_NOT_FOUND", "Conflict not found")
        assert_open(one(c, "SELECT state, purged_at FROM tender WHERE id = :t", t=r["tender_id"]))
        note = (body.resolution or "").strip() or None
        n = one(c, """UPDATE conflict SET status = :s, payload = jsonb_set(payload, '{resolution}', to_jsonb(CAST(:n AS text))),
                      resolved_by = CASE WHEN :s = 'open' THEN NULL ELSE CAST(:u AS uuid) END,
                      resolved_at = CASE WHEN :s = 'open' THEN NULL ELSE now() END WHERE id = :i RETURNING *""",
                s=body.status, n=note, u=p.user_id, i=conflict_id)
        record(c, p.org_id, ("user", p.user_id), "conflict.resolve", "conflict", r["id"],
               before={"status": r["status"], "resolution": r["payload"].get("resolution")},
               after={"status": body.status, "resolution": note}, trace_id=request.state.trace_id)
    return _conflict(n)


GROUP_ORDER = "CASE grp WHEN 'bid_documents' THEN 0 WHEN 'eligibility_proof' THEN 1 ELSE 2 END"
CHECKLIST_STATUS = ("pending", "in_progress", "done", "not_applicable")


def _checklist(r: dict) -> dict:
    out = dict(r["payload"])
    out.update(checklist_item_id=str(r["id"]), status=r["status"], owner=r["owner"], note=r["note"], row_version=r["row_version"],
               updated_at=r["updated_at"].isoformat() if r["updated_at"] else None)
    return out


@router.get("/tenders/{tender_id}/checklist")
def list_checklist(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    """1.7.0, D-007 (FR-31): what the bid must contain, from the latest run on each document."""
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        cs = rows(c, f"SELECT * FROM checklist_item WHERE tender_id = :t AND NOT is_superseded ORDER BY {GROUP_ORDER}, order_key, created_at",
                  t=tender_id)
    return [_checklist(r) for r in cs]


class ChecklistIn(BaseModel):
    status: str | None = None
    owner: str | None = Field(default=None, max_length=100)
    note: str | None = Field(default=None, max_length=2000)
    row_version: int | None = None


@router.post("/checklist-items/{item_id}")
def update_checklist_item(item_id: str, body: ChecklistIn, request: Request, p: Principal = Depends(permission("checklist.update"))):
    """1.7.0, D-007 (FR-32): status, owner or note of one checklist item. Audited; a stale row_version gives 409."""
    if body.status is not None and body.status not in CHECKLIST_STATUS:
        raise ApiError(422, "E_VALIDATION", "Unknown status", errors=[{"loc": ["status"], "msg": ", ".join(CHECKLIST_STATUS)}])
    try:
        uuid.UUID(item_id)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Checklist item not found")
    sent = body.model_dump(exclude_unset=True)
    with request.app.state.db.org(p.org_id) as c:
        r = one(c, "SELECT * FROM checklist_item WHERE id = :i FOR UPDATE", i=item_id)
        if not r:
            raise ApiError(404, "E_NOT_FOUND", "Checklist item not found")
        if r["is_superseded"]:
            raise ApiError(409, "E_CONFLICT_STATE", "This item was replaced by a newer analysis; reload the checklist")
        assert_open(one(c, "SELECT state, purged_at FROM tender WHERE id = :t", t=r["tender_id"]))
        if body.row_version is not None and body.row_version != r["row_version"]:
            raise ApiError(409, "E_STALE_VERSION", "Someone changed this item since you opened it; reload and try again")
        new = {"status": r["status"], "owner": r["owner"], "note": r["note"]}
        if "status" in sent and body.status is not None:
            new["status"] = body.status
        for k in ("owner", "note"):
            if k in sent:
                new[k] = (sent[k] or "").strip() or None
        n = one(c, """UPDATE checklist_item SET status = :s, owner = :o, note = :n, updated_by = CAST(:u AS uuid), updated_at = now(),
                      row_version = row_version + 1 WHERE id = :i RETURNING *""",
                s=new["status"], o=new["owner"], n=new["note"], u=p.user_id, i=item_id)
        record(c, p.org_id, ("user", p.user_id), "checklist.update", "checklist_item", r["id"],
               before={"status": r["status"], "owner": r["owner"], "note": r["note"], "row_version": r["row_version"]},
               after={**new, "row_version": n["row_version"]}, trace_id=request.state.trace_id)
    return _checklist(n)


@router.get("/dashboard")
def dashboard(request: Request, include_archived: bool = False, p: Principal = Depends(permission("tender.view"))):
    """1.6.0, D-006: one row per tender with the counts the portfolio page shows. Counts only, no tender text."""
    with request.app.state.db.org(p.org_id) as c:
        ts = rows(c, "SELECT * FROM tender WHERE (:arch OR archived_at IS NULL) ORDER BY created_at DESC", arch=include_archived)
        req = {str(r["tender_id"]): r for r in rows(c, """
            SELECT tender_id, count(*) AS total,
                   count(*) FILTER (WHERE review_status <> 'pending') AS reviewed,
                   count(*) FILTER (WHERE modality = 'mandatory') AS mandatory,
                   count(*) FILTER (WHERE disqualifying) AS disqualifying,
                   count(*) FILTER (WHERE found_by ? 'model') AS by_model
            FROM requirement WHERE NOT is_superseded GROUP BY tender_id""")}
        cats = {}
        for r in rows(c, "SELECT tender_id, category, count(*) AS n FROM requirement WHERE NOT is_superseded GROUP BY 1, 2"):
            cats.setdefault(str(r["tender_id"]), {})[r["category"]] = r["n"]
        conf = {str(r["tender_id"]): r for r in rows(c, """
            SELECT tender_id, count(*) FILTER (WHERE status = 'open') AS open,
                   count(*) FILTER (WHERE status = 'open' AND severity = 'critical') AS critical, count(*) AS total
            FROM conflict WHERE NOT is_superseded GROUP BY tender_id""")}
        docs = {str(r["tender_id"]): r for r in rows(c, """
            SELECT d.tender_id, count(DISTINCT v.id) AS documents, count(DISTINCT cd.document_version_id) AS parsed
            FROM document d JOIN document_version v ON v.document_id = d.id
            LEFT JOIN canonical_document cd ON cd.document_version_id = v.id GROUP BY d.tender_id""")}
        tasks = {str(r["tender_id"]): r for r in rows(c, """
            SELECT tender_id, count(*) FILTER (WHERE state NOT IN ('approved', 'cancelled')) AS open,
                   count(*) FILTER (WHERE state NOT IN ('approved', 'cancelled') AND due_at < now()) AS overdue
            FROM task GROUP BY tender_id""")}
        chk = {str(r["tender_id"]): r for r in rows(c, """
            SELECT tender_id, count(*) AS total, count(*) FILTER (WHERE status IN ('done', 'not_applicable')) AS done
            FROM checklist_item WHERE NOT is_superseded GROUP BY tender_id""")}
        busy = {str(r["tender_id"]) for r in rows(c, "SELECT DISTINCT tender_id FROM job WHERE state IN ('queued','leased','running') AND tender_id IS NOT NULL")}
    out = []
    for t in ts:
        k = str(t["id"])
        q, f, d = req.get(k) or {}, conf.get(k) or {}, docs.get(k) or {}
        out.append({"tender": S.tender(t), "documents": d.get("documents", 0), "parsed": d.get("parsed", 0), "processing": k in busy,
                    "requirements": q.get("total", 0), "reviewed": q.get("reviewed", 0), "mandatory": q.get("mandatory", 0),
                    "disqualifying": q.get("disqualifying", 0), "by_model": q.get("by_model", 0), "by_category": cats.get(k, {}),
                    "conflicts_open": f.get("open", 0), "conflicts_critical": f.get("critical", 0),
                    "tasks_open": (tasks.get(k) or {}).get("open", 0), "tasks_overdue": (tasks.get(k) or {}).get("overdue", 0),
                    "checklist_done": (chk.get(k) or {}).get("done", 0), "checklist_total": (chk.get(k) or {}).get("total", 0)})
    return {"items": out}


DV_SQL = """SELECT v.*, d.tender_id, d.doc_type FROM document_version v JOIN document d ON d.id = v.document_id"""


def queue_job(c, p_org: str, tender_id, job_type: str, inp: dict, key: str, actor, trace_id) -> tuple[dict, bool]:
    existing = one(c, "SELECT * FROM job WHERE idempotency_key = :k", k=key)
    if existing:
        return existing, False
    inp, pack_version = packs.stamp(c, inp)              # D-014: the active pack travels with the job
    j = one(c, """INSERT INTO job (organization_id, tender_id, job_type, attempt, input, idempotency_key, pack_version)
                  VALUES (:o, :t, :jt, 1, CAST(:i AS jsonb), :k, :pv) RETURNING *""",
            o=p_org, t=tender_id, jt=job_type, i=json.dumps(inp), k=key, pv=pack_version)
    c.execute(text("UPDATE tender SET state = 'processing', row_version = row_version + 1 WHERE id = :t AND state = 'draft'"), {"t": tender_id})
    record(c, p_org, actor, "job.queue", "job", j["id"], after={"job_type": job_type, "input": inp}, trace_id=trace_id)
    return j, True


@router.get("/tenders/{tender_id}/documents")
def list_documents(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        return [S.document_version(r) for r in rows(c, DV_SQL + " WHERE d.tender_id = :t ORDER BY v.uploaded_at, v.version_no", t=tender_id)]


@router.post("/tenders/{tender_id}/documents", status_code=201)
async def upload_document(tender_id: str, request: Request, response: Response, file: UploadFile = File(...),
                          doc_type: str = Form("other"), supersedes_version_id: str | None = Form(None),
                          p: Principal = Depends(permission("document.upload"))):
    st = request.app.state
    auto = doc_type == "auto"                 # D-016: the fast lane decides the type; a person can change it ("Mark as")
    if auto:
        doc_type = "other"
    if doc_type not in DOC_TYPES:
        raise ApiError(422, "E_VALIDATION", "Unknown document type", errors=[{"loc": ["doc_type"], "msg": "not allowed"}])
    data = await file.read(st.settings.max_upload_mb * 2**20 + 1)
    if len(data) > st.settings.max_upload_mb * 2**20:
        raise ApiError(413, "E_TOO_LARGE", f"Files over {st.settings.max_upload_mb} MB are not accepted")
    if not data:
        raise ApiError(422, "E_CORRUPT", "The file is empty")
    name = (file.filename or "upload").replace("\\", "/").split("/")[-1][:255]
    mime = sniff(data, name)
    sha, key = st.files.put(data)
    with st.db.org(p.org_id) as c:
        assert_open(_tender(c, tender_id))
        dup = one(c, DV_SQL + " WHERE d.tender_id = :t AND v.sha256 = :h ORDER BY v.uploaded_at LIMIT 1", t=tender_id, h=sha)
        if dup:     # identical bytes already in this tender: no new version, no new job
            response.status_code = 200
            return S.document_version(dup)
        if supersedes_version_id:
            prev = one(c, DV_SQL + " WHERE v.id::text = :v AND d.tender_id = :t", v=supersedes_version_id, t=tender_id)
            if not prev:
                raise ApiError(404, "E_NOT_FOUND", "The version to supersede was not found in this tender")
            doc_id = prev["document_id"]
            vno = one(c, "SELECT max(version_no) + 1 AS n FROM document_version WHERE document_id = :d", d=doc_id)["n"]
        else:
            doc_id = one(c, """INSERT INTO document (organization_id, tender_id, doc_type, display_name, type_source)
                            VALUES (:o, :t, :dt, :n, :ts) RETURNING id""",
                         o=p.org_id, t=tender_id, dt=doc_type, n=name, ts="pending" if auto else "user")["id"]
            vno = 1
        v = one(c, """INSERT INTO document_version (organization_id, document_id, version_no, filename, sha256, storage_key, mime_type,
                      size_bytes, supersedes_version_id, uploaded_by) VALUES (:o, :d, :n, :f, :h, :k, :m, :s, :sv, :u) RETURNING id""",
                o=p.org_id, d=doc_id, n=vno, f=name, h=sha, k=key, m=mime, s=len(data), sv=supersedes_version_id, u=p.user_id)
        meta = S.document_version(one(c, DV_SQL + " WHERE v.id = :v", v=v["id"]))
        record(c, p.org_id, ("user", p.user_id), "document.upload", "document_version", v["id"],
               after={k: meta[k] for k in ("document_id", "doc_type", "sha256", "size_bytes", "version_no", "supersedes_version_id")},
               trace_id=request.state.trace_id)
        if mime == "application/pdf" and st.settings.fast_lane:   # D-016: seconds, before the full read
            queue_job(c, p.org_id, tender_id, "triage_document", {"document_version_ids": [meta["document_version_id"]],
                                                                 "options": {"filename": name}},
                      f"triage-{meta['document_version_id']}", ("user", p.user_id), request.state.trace_id)
        if mime == "application/pdf":
            queue_job(c, p.org_id, tender_id, "parse_document", {"document_version_ids": [meta["document_version_id"]]},
                      f"parse-{meta['document_version_id']}", ("user", p.user_id), request.state.trace_id)
    return meta


def _version(c, vid: str) -> dict:
    try:
        uuid.UUID(vid)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Document version not found")
    r = one(c, DV_SQL + " WHERE v.id = :v", v=vid)
    if not r:
        raise ApiError(404, "E_NOT_FOUND", "Document version not found")
    return r


@router.get("/document-versions/{id}/content")
def content(id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        v = _version(c, id)
        if v["tender_id"] and (one(c, "SELECT purged_at FROM tender WHERE id = :t", t=v["tender_id"]) or {}).get("purged_at"):
            raise ApiError(410, "E_GONE", "This file was deleted under the retention policy")
    return FileResponse(request.app.state.files.path(v["storage_key"]), media_type=v["mime_type"],
                        headers={"Content-Disposition": f'inline; filename="{v["sha256"][:12]}"', "Cache-Control": "private, max-age=3600"})


@router.get("/document-versions/{id}/canonical")
def canonical(id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _version(c, id)
        r = one(c, "SELECT payload FROM canonical_document WHERE document_version_id = :v ORDER BY created_at DESC LIMIT 1", v=id)
    if not r:
        raise ApiError(404, "E_NOT_FOUND", "This version has not been parsed yet")
    return r["payload"]


@router.get("/document-versions/{id}/outline")
def document_outline(id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    """Contract 1.4.0 (D-004): headings of the latest parse with level and page. The worker sets each heading's
    section_path from its numbering (docintel/sections.py), so its length is the heading's level."""
    with request.app.state.db.org(p.org_id) as c:
        _version(c, id)
        r = one(c, "SELECT 1 AS ok FROM canonical_document WHERE document_version_id = :v LIMIT 1", v=id)
        if not r:
            raise ApiError(404, "E_NOT_FOUND", "This version has not been parsed yet")
        heads = rows(c, """SELECT b->>'text' AS title, greatest(jsonb_array_length(coalesce(b->'section_path', '[]')), 1) AS level,
                             (b->>'page')::int AS page, b->>'block_id' AS block_id
                           FROM (SELECT payload FROM canonical_document WHERE document_version_id = :v ORDER BY created_at DESC LIMIT 1) d,
                                jsonb_array_elements(d.payload->'blocks') b
                           WHERE b->>'type' = 'heading' AND length(trim(b->>'text')) > 0""", v=id)
    return [{"title": h["title"].strip()[:200], "level": h["level"], "page": h["page"], "block_id": h["block_id"]} for h in heads]


@router.get("/document-versions/{id}/coverage")
def coverage(id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    """Contract 1.1.0: page coverage of the latest parse, without sending the whole CDR to the browser."""
    with request.app.state.db.org(p.org_id) as c:
        _version(c, id)
        r = one(c, """SELECT parser_name, parser_version, coverage, created_at,
                        ARRAY(SELECT (pg->>'page')::int FROM jsonb_array_elements(payload->'pages') pg
                              WHERE pg->'quality'->'flags' ? 'no_text_layer' ORDER BY 1) AS no_text_pages,
                        ARRAY(SELECT (pg->>'page')::int FROM jsonb_array_elements(payload->'pages') pg
                              WHERE pg->'quality'->'flags' ? 'coverage_fallback' ORDER BY 1) AS fallback_pages,
                        ARRAY(SELECT (pg->>'page')::int FROM jsonb_array_elements(payload->'pages') pg
                              WHERE pg->>'text_source' = 'ocr' ORDER BY 1) AS ocr_pages
                      FROM canonical_document WHERE document_version_id = :v ORDER BY created_at DESC LIMIT 1""", v=id)
    if not r:
        raise ApiError(404, "E_NOT_FOUND", "This version has not been parsed yet")
    return {"document_version_id": id, "parser": {"name": r["parser_name"], "version": r["parser_version"]},
            **r["coverage"], "no_text_pages": list(r["no_text_pages"]), "fallback_pages": list(r["fallback_pages"]), "ocr_pages": list(r["ocr_pages"]),
            "parsed_at": r["created_at"].isoformat()}


class JobIn(BaseModel):
    job_type: str
    document_version_ids: list[str] = []


@router.get("/tenders/{tender_id}/jobs")
def list_jobs(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        return [S.status(r) for r in rows(c, "SELECT * FROM job WHERE tender_id = :t ORDER BY created_at", t=tender_id)]


@router.post("/tenders/{tender_id}/jobs", status_code=202)
def start_job(tender_id: str, body: JobIn, request: Request, idempotency_key: str | None = Header(None),
              p: Principal = Depends(permission("analysis.start"))):
    if body.job_type not in JOB_TYPES:
        raise ApiError(422, "E_VALIDATION", "Unknown job type", errors=[{"loc": ["job_type"], "msg": "not allowed"}])
    key = idempotency_key or f"{body.job_type}-{tender_id}-{uuid.uuid4()}"
    with request.app.state.db.org(p.org_id) as c:
        assert_open(_tender(c, tender_id))
        for vid in body.document_version_ids:
            v = _version(c, vid)
            if str(v["tender_id"]) != tender_id:
                raise ApiError(422, "E_VALIDATION", "Document version belongs to another tender")
        j, _ = queue_job(c, p.org_id, tender_id, body.job_type, {"document_version_ids": body.document_version_ids},
                         key, ("user", p.user_id), request.state.trace_id)
    return JSONResponse(S.job(j), status_code=202)


@router.get("/tenders/{tender_id}/requirements")
def list_requirements(tender_id: str, request: Request, category: str | None = None,
                      p: Principal = Depends(permission("tender.view"))):
    """Read-only in P2. Review actions belong to T-307 and T-403."""
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        return requirements_for(c, tender_id, category)


def requirements_for(c, tender_id: str, category: str | None = None) -> list[dict]:
    """Current requirements of a tender as extracted-requirement payloads (also used by the JSON export, D-012)."""
    reqs = rows(c, """SELECT * FROM requirement WHERE tender_id = :t AND NOT is_superseded
                      AND (CAST(:cat AS text) IS NULL OR category = :cat) ORDER BY order_key NULLS LAST, created_at""", t=tender_id, cat=category)
    ev = rows(c, "SELECT * FROM evidence_ref WHERE owner_type = 'requirement' AND owner_id = ANY(CAST(:ids AS uuid[]))",
              ids=[str(r["id"]) for r in reqs])
    amended = {}
    for l in rows(c, """SELECT l.requirement_id, l.amendment_id FROM amendment_link l JOIN amendment a ON a.id = l.amendment_id
                         WHERE a.tender_id = :t AND NOT a.is_superseded AND l.basis <> 'page' ORDER BY l.score DESC""", t=tender_id):
        amended.setdefault(str(l["requirement_id"]), []).append(str(l["amendment_id"]))
    by = {}
    for e in ev:
        by.setdefault(str(e["owner_id"]), []).append({"document_version_id": str(e["document_version_id"]), "page": e["page"], "bbox": e["bbox"],
                                                     "block_id": e["block_id"], "table_id": e["table_id"], "row": e["row_no"],
                                                     "quote": e["quote"], "verification": e["verification"], "source_url": None})
    out = []
    for r in reqs:
        out.append({"requirement_id": str(r["id"]), "tender_id": str(r["tender_id"]), "category": r["category"], "subcategory": r["subcategory"],
                    "attribute": r["attribute"], "text": r["text"], "normalized": r["normalized"], "modality": r["modality"],
                    "disqualifying": r["disqualifying"], "marks": float(r["marks"]) if r["marks"] is not None else None,
                    "proof_required": r["proof_required"], "response_scheme": r["response_scheme"], "order_key": r["order_key"],
                    "sources": by.get(str(r["id"]), []), "confidence": float(r["confidence"]), "needs_review": r["needs_review"],
                    "review_status": r["review_status"], "run_id": str(r["run_id"]), "found_by": r.get("found_by"),
                    "amended_by": amended.get(str(r["id"]))})
    return out


@router.get("/audit/verify")
def audit_verify(request: Request, p: Principal = Depends(permission("audit.view"))):
    with request.app.state.db.org(p.org_id) as c:
        return verify_chain(c)
