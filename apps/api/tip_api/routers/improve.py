"""Improvement loop (P7, decision D-014, contract 1.13.0): feedback triage (FR-43), the regression set, and
intelligence packs with a gate and rollback (FR-45).

GET  /feedback                       reviewer corrections with their triage state, and counts by reason and by extractor
POST /feedback/{id}/triage           new, regression (adds a regression case with the expected result) or dismissed
GET  /regression-cases               the active cases
GET  /packs                          every pack with its state and last gate
POST /packs                          a draft pack: version and settings (pack.activate)
POST /packs/{id}/evaluate            queue evaluate_pack: the rule extractor runs every case with the draft's settings
POST /packs/{id}/activate            only when its last gate covered every active case and none failed
POST /packs/rollback                 reactivate the previously active pack
"""
import json
import re
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from .. import packs, serialize as S
from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, permission
from .core import queue_job

router = APIRouter()


def _uuid(v, what):
    try:
        uuid.UUID(str(v))
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", f"{what} not found")


@router.get("/feedback")
def list_feedback(request: Request, state: str | None = None, reason: str | None = None, p: Principal = Depends(permission("triage.manage"))):
    with request.app.state.db.org(p.org_id) as c:
        fs = rows(c, """SELECT f.*, coalesce(t.state, 'new') AS triage_state, t.note AS triage_note, t.row_version AS triage_version,
                          u.display_name AS reviewer, q.text AS target_text, q.category, q.modality, q.found_by, q.tender_id,
                          (SELECT row_to_json(e) FROM (SELECT document_version_id, page, quote FROM evidence_ref
                             WHERE owner_type = 'requirement' AND owner_id = f.target_id ORDER BY id LIMIT 1) e) AS source
                        FROM feedback f LEFT JOIN feedback_triage t ON t.feedback_id = f.id JOIN app_user u ON u.id = f.reviewer_id
                        LEFT JOIN requirement q ON q.id = f.target_id AND f.target_type = 'requirement'
                        WHERE f.action <> 'approve' AND (CAST(:s AS text) IS NULL OR coalesce(t.state, 'new') = :s)
                          AND (CAST(:r AS text) IS NULL OR f.reason_code = :r)
                        ORDER BY f.created_at DESC LIMIT 500""", s=state, r=reason)
    by_reason, by_extractor = {}, {}
    out = []
    for f in fs:
        by_reason[f["reason_code"]] = by_reason.get(f["reason_code"], 0) + 1
        for x in (f["found_by"] or ["unknown"]):
            by_extractor[x] = by_extractor.get(x, 0) + 1
        out.append({"feedback_id": str(f["id"]), "target_type": f["target_type"], "target_id": str(f["target_id"]), "action": f["action"],
                    "reason_code": f["reason_code"], "comment": f["comment"], "before": f["before"], "after": f["after"], "reviewer": f["reviewer"],
                    "created_at": S._iso(f["created_at"]), "triage_state": f["triage_state"], "triage_note": f["triage_note"],
                    "target_text": (f["target_text"] or "")[:600] or None, "category": f["category"], "modality": f["modality"],
                    "found_by": f["found_by"], "tender_id": str(f["tender_id"]) if f["tender_id"] else None, "source": f["source"]})
    return {"items": out, "by_reason": by_reason, "by_extractor": by_extractor}


class Expected(BaseModel):
    model_config = ConfigDict(extra="forbid")
    present: bool = True
    category: str | None = None
    modality: Literal["mandatory", "preferred", "informational", "unknown"] | None = None
    disqualifying: bool | None = None


class TriageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: Literal["new", "regression", "dismissed"]
    note: str | None = Field(default=None, max_length=2000)
    expected: Expected | None = None


@router.post("/feedback/{feedback_id}/triage")
def triage(feedback_id: str, body: TriageIn, request: Request, p: Principal = Depends(permission("triage.manage"))):
    """A correction kept for regression becomes a case: the requirement's first quote and page, with what the extractor
    must produce there. A rejected item ("false item") defaults to present = false."""
    _uuid(feedback_id, "Feedback")
    with request.app.state.db.org(p.org_id) as c:
        f = one(c, "SELECT * FROM feedback WHERE id = :i", i=feedback_id)
        if not f:
            raise ApiError(404, "E_NOT_FOUND", "Feedback not found")
        case_id = None
        if body.state == "regression":
            if f["target_type"] != "requirement":
                raise ApiError(422, "E_VALIDATION", "Only requirement corrections become regression cases in this release")
            src = one(c, "SELECT document_version_id, page, quote FROM evidence_ref WHERE owner_type = 'requirement' AND owner_id = :t ORDER BY id LIMIT 1",
                      t=f["target_id"])
            if not src:
                raise ApiError(422, "E_VALIDATION", "The item has no quote to build a case from")
            exp = body.expected.model_dump(exclude_none=True) if body.expected else {"present": f["action"] != "reject"}
            existing = one(c, "SELECT id FROM regression_case WHERE feedback_id = :f", f=feedback_id)
            if existing:
                c.execute(text("UPDATE regression_case SET expected = CAST(:e AS jsonb), is_active = true WHERE id = :i"),
                          {"e": json.dumps(exp), "i": existing["id"]})
                case_id = str(existing["id"])
            else:
                case_id = str(one(c, """INSERT INTO regression_case (organization_id, feedback_id, document_version_id, page, quote, expected, created_by)
                                         VALUES (:o, :f, :v, :p, :q, CAST(:e AS jsonb), :u) RETURNING id""",
                                  o=p.org_id, f=feedback_id, v=src["document_version_id"], p=src["page"], q=src["quote"], e=json.dumps(exp), u=p.user_id)["id"])
        else:
            c.execute(text("UPDATE regression_case SET is_active = false WHERE feedback_id = :f"), {"f": feedback_id})
        c.execute(text("""INSERT INTO feedback_triage (feedback_id, organization_id, state, note, triaged_by, triaged_at) VALUES (:f, :o, :s, :n, :u, now())
                          ON CONFLICT (feedback_id) DO UPDATE SET state = EXCLUDED.state, note = EXCLUDED.note, triaged_by = EXCLUDED.triaged_by,
                          triaged_at = now(), row_version = feedback_triage.row_version + 1"""),
                  {"f": feedback_id, "o": p.org_id, "s": body.state, "n": (body.note or "").strip() or None, "u": p.user_id})
        record(c, p.org_id, ("user", p.user_id), "feedback.triage", "feedback", feedback_id, after={"state": body.state, "case_id": case_id},
               trace_id=request.state.trace_id)
    return {"feedback_id": feedback_id, "triage_state": body.state, "case_id": case_id}


def _cases(c) -> list[dict]:
    return [{"case_id": str(r["id"]), "document_version_id": str(r["document_version_id"]), "page": r["page"], "quote": r["quote"],
             "expected": r["expected"], "feedback_id": str(r["feedback_id"]) if r["feedback_id"] else None, "created_at": S._iso(r["created_at"])}
            for r in rows(c, "SELECT * FROM regression_case WHERE is_active ORDER BY created_at")]


@router.get("/regression-cases")
def regression_cases(request: Request, p: Principal = Depends(permission("triage.manage"))):
    with request.app.state.db.org(p.org_id) as c:
        return _cases(c)


def pack_out(r: dict, case_ids: list[str] | None = None) -> dict:
    gate = r["gate"]
    current = case_ids is not None and gate is not None and sorted(gate.get("case_ids", [])) == sorted(case_ids)
    return {"pack_id": str(r["id"]), "version": r["version"], "settings": r["settings"], "notes": r["notes"], "state": r["state"],
            "gate": gate, "gate_current": current, "gate_passed": bool(current and gate.get("failed", 1) == 0),
            "evaluated_at": S._iso(r["evaluated_at"]), "created_at": S._iso(r["created_at"]), "activated_at": S._iso(r["activated_at"])}


@router.get("/packs")
def list_packs(request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        ids = [x["case_id"] for x in _cases(c)]
        return [pack_out(r, ids) for r in rows(c, "SELECT * FROM intelligence_pack ORDER BY created_at DESC")]


class PackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    settings: dict
    notes: str | None = Field(default=None, max_length=2000)


@router.post("/packs", status_code=201)
def create_pack(body: PackIn, request: Request, p: Principal = Depends(permission("pack.activate"))):
    bad = packs.problems(body.settings)
    if bad:
        raise ApiError(422, "E_VALIDATION", "; ".join(bad))
    with request.app.state.db.org(p.org_id) as c:
        if one(c, "SELECT 1 FROM intelligence_pack WHERE version = :v", v=body.version):
            raise ApiError(409, "E_CONFLICT_STATE", "A pack with this version already exists")
        r = one(c, """INSERT INTO intelligence_pack (organization_id, version, settings, notes, created_by) VALUES (:o, :v, CAST(:s AS jsonb), :n, :u)
                      RETURNING *""", o=p.org_id, v=body.version, s=json.dumps(body.settings), n=body.notes, u=p.user_id)
        record(c, p.org_id, ("user", p.user_id), "pack.create", "intelligence_pack", r["id"], after={"version": body.version, "settings": body.settings},
               trace_id=request.state.trace_id)
        return pack_out(r, [x["case_id"] for x in _cases(c)])


def _pack(c, pack_id: str) -> dict:
    _uuid(pack_id, "Pack")
    r = one(c, "SELECT * FROM intelligence_pack WHERE id = :i FOR UPDATE", i=pack_id)
    if not r:
        raise ApiError(404, "E_NOT_FOUND", "Pack not found")
    return r


@router.post("/packs/{pack_id}/evaluate", status_code=202)
def evaluate(pack_id: str, request: Request, p: Principal = Depends(permission("pack.activate"))):
    with request.app.state.db.org(p.org_id) as c:
        r = _pack(c, pack_id)
        cases = _cases(c)
        j, _ = queue_job(c, p.org_id, None, "evaluate_pack",
                         {"document_version_ids": sorted({x["document_version_id"] for x in cases}),
                          "options": {"pack": r["settings"], "pack_version": r["version"], "pack_id": pack_id,
                                      "cases": [{k: x[k] for k in ("case_id", "document_version_id", "page", "quote", "expected")} for x in cases]}},
                         f"evaluate-{pack_id}-{uuid.uuid4()}", ("user", p.user_id), request.state.trace_id)
        c.execute(text("UPDATE intelligence_pack SET evaluation_job_id = :j WHERE id = :i"), {"j": j["id"], "i": pack_id})
    return S.job(j)


@router.post("/packs/{pack_id}/activate")
def activate(pack_id: str, request: Request, p: Principal = Depends(permission("pack.activate"))):
    """FR-45: a failed or out-of-date gate blocks activation. The previously active pack is retired, kept for rollback."""
    with request.app.state.db.org(p.org_id) as c:
        r = _pack(c, pack_id)
        out = pack_out(r, [x["case_id"] for x in _cases(c)])
        if r["state"] == "active":
            raise ApiError(409, "E_CONFLICT_STATE", "This pack is already active")
        if not out["gate_current"]:
            raise ApiError(409, "E_CONFLICT_STATE", "Evaluate the pack on the current regression set first")
        if not out["gate_passed"]:
            raise ApiError(409, "E_CONFLICT_STATE", f"The gate failed: {r['gate'].get('failed')} of {r['gate'].get('total')} regression case(s)")
        prev = packs.active(c)
        if prev:
            c.execute(text("UPDATE intelligence_pack SET state = 'retired' WHERE id = :i"), {"i": prev["id"]})
        n = one(c, "UPDATE intelligence_pack SET state = 'active', activated_by = :u, activated_at = now() WHERE id = :i RETURNING *", u=p.user_id, i=pack_id)
        record(c, p.org_id, ("user", p.user_id), "pack.activate", "intelligence_pack", pack_id,
               before={"active": prev["version"] if prev else None}, after={"active": r["version"], "gate": r["gate"]}, trace_id=request.state.trace_id)
        return pack_out(n, [x["case_id"] for x in _cases(c)])


@router.post("/packs/rollback")
def rollback(request: Request, p: Principal = Depends(permission("pack.activate"))):
    """Reactivate the pack that was active before the current one. It passed its gate when it was activated."""
    with request.app.state.db.org(p.org_id) as c:
        cur = packs.active(c)
        prev = one(c, """SELECT * FROM intelligence_pack WHERE state = 'retired' AND activated_at IS NOT NULL
                         AND (CAST(:cur AS uuid) IS NULL OR id <> CAST(:cur AS uuid)) ORDER BY activated_at DESC LIMIT 1""",
                   cur=str(cur["id"]) if cur else None)
        if not prev:
            raise ApiError(409, "E_CONFLICT_STATE", "There is no earlier pack to roll back to")
        if cur:
            c.execute(text("UPDATE intelligence_pack SET state = 'retired' WHERE id = :i"), {"i": cur["id"]})
        n = one(c, "UPDATE intelligence_pack SET state = 'active', activated_by = :u, activated_at = now() WHERE id = :i RETURNING *",
                u=p.user_id, i=prev["id"])
        record(c, p.org_id, ("user", p.user_id), "pack.rollback", "intelligence_pack", prev["id"],
               before={"active": cur["version"] if cur else None}, after={"active": prev["version"]}, trace_id=request.state.trace_id)
        return pack_out(n, [x["case_id"] for x in _cases(c)])


def apply_gate(c, j: dict, body: dict):
    """Called when an evaluate_pack job succeeds: store its gate on the pack it evaluated."""
    gate = ((body.get("manifest") or {}).get("metrics") or {}).get("gate")
    pid = ((j["input"] or {}).get("options") or {}).get("pack_id")
    if not gate or not pid or not re.fullmatch(r"[0-9a-f-]{36}", str(pid)):
        raise ApiError(422, "E_SCHEMA_INVALID", "An evaluation result needs manifest.metrics.gate")
    for k in ("passed", "failed", "total", "case_ids"):
        if k not in gate:
            raise ApiError(422, "E_SCHEMA_INVALID", f"gate.{k} is missing")
    c.execute(text("UPDATE intelligence_pack SET gate = CAST(:g AS jsonb), evaluated_at = now() WHERE id = :i"), {"g": json.dumps(gate), "i": pid})
