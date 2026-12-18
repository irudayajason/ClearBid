"""Decision workflow (P6a, decision D-011, contract 1.10.0): the tender lifecycle of Document 07 section 4, the
eligibility self-assessment (FR-27), the go/no-go brief (FR-28) and the recorded decision. The system never decides:
it shows blockers and gaps, and a Manager records go or no-go with a rationale. Every transition is audited and kept.

GET  /tenders/{id}/transitions   current state, the moves this user can make (and what blocks them), history
POST /tenders/{id}/transitions   make a move (If-Match: the tender's row_version)
GET  /tenders/{id}/eligibility   met / not_met / data_not_found / needs_review for each eligibility criterion
GET  /tenders/{id}/brief         blockers, gaps, conflicts, progress, deadlines and past decisions
POST /tenders/{id}/decision      the Manager's go or no-go, with a snapshot of the brief
"""
import json
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from .. import eligibility, serialize as S
from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, current_user, permission
from .core import CLOSED, _tender

router = APIRouter()
IST = ZoneInfo("Asia/Kolkata")
LABEL = {"go_no_go_pending": "Ask for a go/no-go decision", "cancelled": "Cancel the tender", "final_review": "Send for final review",
         "in_preparation": "Return to preparation", "ready_to_submit": "Approve for submission", "submitted": "Record submission",
         "won": "Record outcome: won", "lost": "Record outcome: lost", "withdrawn": "Withdraw", "draft": "Back to draft"}
# (from, to): permission. go_no_go_pending -> in_preparation / no_go happen only through POST /decision.
MOVES = {
    ("draft", "cancelled"): "tender.advance",
    ("analysis_ready", "go_no_go_pending"): "tender.advance",
    ("analysis_ready", "cancelled"): "tender.advance",
    ("no_go", "go_no_go_pending"): "decision.record",
    ("in_preparation", "final_review"): "tender.advance",
    ("final_review", "in_preparation"): "bid.approve",
    ("final_review", "ready_to_submit"): "bid.approve",
    ("ready_to_submit", "submitted"): "tender.advance",
    ("submitted", "won"): "tender.advance",
    ("submitted", "lost"): "tender.advance",
    ("in_preparation", "withdrawn"): "decision.record",
    ("ready_to_submit", "withdrawn"): "decision.record",
}


def ref_date(t: dict) -> date:
    at = t.get("submission_at")
    return at.astimezone(IST).date() if at else datetime.now(IST).date()


def eligibility_for(c, t: dict) -> dict:
    reqs = rows(c, """SELECT r.id, r.text, r.category, r.modality, r.disqualifying, r.normalized, r.review_status, r.reviewed_value,
                        r.document_version_id,
                        (SELECT min(e.page) FROM evidence_ref e WHERE e.owner_type = 'requirement' AND e.owner_id = r.id) AS page
                      FROM requirement r WHERE r.tender_id = :t AND NOT r.is_superseded AND r.category = 'eligibility'
                      ORDER BY r.order_key NULLS LAST""", t=t["id"])
    ev = rows(c, "SELECT * FROM company_evidence WHERE is_active")
    return eligibility.assess(reqs, ev, ref_date(t))


def blockers(c, t: dict, to_state: str) -> list[str]:
    """What stops a move, in plain words. Empty means the move is allowed."""
    tid = t["id"]
    out = []
    if to_state == "go_no_go_pending" and not one(c, """SELECT 1 FROM canonical_document cd JOIN document_version v ON v.id = cd.document_version_id
                                                      JOIN document d ON d.id = v.document_id WHERE d.tender_id = :t LIMIT 1""", t=tid):
        out.append("No document has been read yet")
    if to_state in ("final_review",):
        n = one(c, """SELECT count(*) AS n FROM checklist_item WHERE tender_id = :t AND NOT is_superseded
                      AND status NOT IN ('done', 'not_applicable')""", t=tid)["n"]
        if n:
            out.append(f"{n} checklist item(s) are not done or marked not applicable")
    if to_state == "ready_to_submit":
        n = one(c, """SELECT count(*) AS n FROM requirement WHERE tender_id = :t AND NOT is_superseded AND disqualifying
                      AND review_status = 'pending'""", t=tid)["n"]
        if n:
            out.append(f"{n} item(s) that may reject the bid are not reviewed")
        k = one(c, "SELECT count(*) AS n FROM conflict WHERE tender_id = :t AND NOT is_superseded AND status = 'open' AND severity = 'critical'", t=tid)["n"]
        if k:
            out.append(f"{k} critical conflict(s) are open")
    return out


def _history(c, tid) -> list[dict]:
    return [{"from_state": h["from_state"], "to_state": h["to_state"], "reason": h["reason"], "portal_reference": h["portal_reference"],
             "actor": h["actor"], "at": S._iso(h["at"])}
            for h in rows(c, """SELECT h.*, u.display_name AS actor FROM tender_transition h LEFT JOIN app_user u ON u.id = h.actor_id
                                WHERE h.tender_id = :t ORDER BY h.id""", t=tid)]


def _move(c, p: Principal, t: dict, to_state: str, reason: str | None, portal_reference: str | None, trace_id: str) -> dict:
    n = one(c, "UPDATE tender SET state = :s, row_version = row_version + 1 WHERE id = :t RETURNING *", s=to_state, t=t["id"])
    c.execute(text("""INSERT INTO tender_transition (organization_id, tender_id, from_state, to_state, reason, portal_reference, actor_id)
                      VALUES (:o, :t, :f, :to, :r, :pr, :u)"""),
              {"o": p.org_id, "t": t["id"], "f": t["state"], "to": to_state, "r": reason, "pr": portal_reference, "u": p.user_id})
    record(c, p.org_id, ("user", p.user_id), "tender.transition", "tender", t["id"], before={"state": t["state"]},
           after={"state": to_state, "reason": reason, "portal_reference": portal_reference}, trace_id=trace_id)
    return n


@router.get("/tenders/{tender_id}/transitions")
def transitions(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        t = _tender(c, tender_id)
        allowed = []
        for (f, to), perm in MOVES.items():
            if f != t["state"]:
                continue
            allowed.append({"to_state": to, "label": LABEL.get(to, to), "permitted": perm in p.permissions,
                            "blocked_by": blockers(c, t, to), "needs_reason": to in ("cancelled", "in_preparation", "withdrawn", "lost", "won"),
                            "needs_portal_reference": to == "submitted"})
        if t["state"] == "go_no_go_pending":
            allowed.append({"to_state": "in_preparation", "label": "Record the go/no-go decision", "permitted": "decision.record" in p.permissions,
                            "blocked_by": [], "needs_reason": True, "needs_portal_reference": False, "via": "decision"})
        return {"state": t["state"], "row_version": t["row_version"], "allowed": allowed, "history": _history(c, t["id"]),
                "read_only": t["state"] in CLOSED}


class MoveIn(BaseModel):
    to_state: str
    reason: str | None = Field(default=None, max_length=2000)
    portal_reference: str | None = Field(default=None, max_length=200)


@router.post("/tenders/{tender_id}/transitions")
def transition(tender_id: str, body: MoveIn, request: Request, if_match: str | None = Header(None), p: Principal = Depends(current_user)):
    if not if_match:
        raise ApiError(428, "E_PRECONDITION_REQUIRED", "If-Match with the tender's row version is required")
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        t = one(c, "SELECT * FROM tender WHERE id = :t FOR UPDATE", t=tender_id)
        p.require("tender.view")
        if str(t["row_version"]) != if_match.removeprefix("W/").strip('"'):
            raise ApiError(409, "E_STALE_VERSION", "The tender changed since you opened it; reload and try again")
        if t["state"] == "go_no_go_pending" and body.to_state in ("in_preparation", "no_go"):
            raise ApiError(409, "E_CONFLICT_STATE", "Record the go/no-go decision instead")
        perm = MOVES.get((t["state"], body.to_state))
        if not perm:
            raise ApiError(409, "E_CONFLICT_STATE", f"A tender in state {t['state']} cannot move to {body.to_state}")
        p.require(perm)
        reason = (body.reason or "").strip() or None
        if body.to_state in ("cancelled", "withdrawn") or (t["state"] == "final_review" and body.to_state == "in_preparation"):
            if not reason:
                raise ApiError(422, "E_VALIDATION", "Say why", errors=[{"loc": ["reason"], "msg": "required"}])
        ref = (body.portal_reference or "").strip() or None
        if body.to_state == "submitted" and not ref:
            raise ApiError(422, "E_VALIDATION", "Record the portal's submission reference", errors=[{"loc": ["portal_reference"], "msg": "required"}])
        b = blockers(c, t, body.to_state)
        if b:
            raise ApiError(409, "E_CONFLICT_STATE", "; ".join(b))
        n = _move(c, p, t, body.to_state, reason, ref, request.state.trace_id)
    return S.tender(n)


@router.get("/tenders/{tender_id}/eligibility")
def get_eligibility(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        return eligibility_for(c, _tender(c, tender_id))


def _deadlines(t: dict) -> list[dict]:
    now = datetime.now(timezone.utc)
    out = []
    for f, label in (("prebid_at", "Pre-bid"), ("submission_at", "Submission"), ("opening_at", "Opening")):
        at = t.get(f)
        if at:
            out.append({"field": f, "label": label, "at": S._iso(at), "days_left": (at - now).days if at > now else -((now - at).days),
                        "passed": at < now})
    return out


def brief_for(c, t: dict) -> dict:
    tid = t["id"]
    el = eligibility_for(c, t)
    conf = rows(c, """SELECT id, attribute, severity, status FROM conflict WHERE tender_id = :t AND NOT is_superseded
                      ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'major' THEN 1 ELSE 2 END""", t=tid)
    chk = one(c, """SELECT count(*) AS total, count(*) FILTER (WHERE status IN ('done', 'not_applicable')) AS done
                    FROM checklist_item WHERE tender_id = :t AND NOT is_superseded""", t=tid)
    rv = one(c, """SELECT count(*) AS total, count(*) FILTER (WHERE review_status <> 'pending') AS reviewed,
                    count(*) FILTER (WHERE review_status = 'pending' AND (modality = 'mandatory' OR disqualifying)) AS pending_mandatory,
                    count(*) FILTER (WHERE disqualifying) AS disqualifying
                   FROM requirement WHERE tender_id = :t AND NOT is_superseded""", t=tid)
    am = one(c, "SELECT count(*) FILTER (WHERE status = 'open') AS open, count(*) AS total FROM amendment WHERE tender_id = :t AND NOT is_superseded", t=tid)
    cov = rows(c, """SELECT v.filename, cd.coverage FROM document_version v JOIN document d ON d.id = v.document_id
                     JOIN LATERAL (SELECT coverage FROM canonical_document WHERE document_version_id = v.id ORDER BY created_at DESC LIMIT 1) cd ON true
                     WHERE d.tender_id = :t""", t=tid)
    unread = [{"document": r["filename"], "pages": len(r["coverage"].get("failed_pages", []))} for r in cov if r["coverage"].get("failed_pages")]
    dl = _deadlines(t)
    crit = [x for x in conf if x["status"] == "open" and x["severity"] == "critical"]
    failed = [i for i in el["items"] if i["mandatory"] and i["status"] == "not_met"]
    unknown = [i for i in el["items"] if i["mandatory"] and i["status"] in ("data_not_found", "needs_review")]
    block = ([{"kind": "conflict", "text": f"Critical conflict open: {x['attribute']}", "ref": str(x["id"])} for x in crit]
             + [{"kind": "eligibility", "text": f"Not met: {i['text'][:160]}", "ref": i["requirement_id"]} for i in failed]
             + [{"kind": "deadline", "text": f"{d['label']} date has passed", "ref": d["field"]} for d in dl if d["passed"] and d["field"] == "submission_at"])
    gaps = [{"kind": "eligibility", "text": f"{'No data' if i['status'] == 'data_not_found' else 'Needs a person'}: {i['text'][:160]}",
             "ref": i["requirement_id"]} for i in unknown]
    gaps += [{"kind": "coverage", "text": f"{u['pages']} page(s) of {u['document']} were not read", "ref": u["document"]} for u in unread]
    comp = one(c, """SELECT count(*) AS total, count(*) FILTER (WHERE r.review_status = 'pending') AS pending
                     FROM compliance_result r JOIN requirement q ON q.id = r.requirement_id
                     WHERE r.tender_id = :t AND NOT r.is_superseded AND NOT q.is_superseded
                       AND q.review_status <> 'rejected'""", t=tid)
    if not comp["total"] and one(c, """SELECT 1 FROM requirement WHERE tender_id = :t AND NOT is_superseded
              AND review_status <> 'rejected' AND modality <> 'not_stated' AND category IN ('technical','scope','bom') LIMIT 1""", t=tid):
        gaps.append({"kind": "compliance", "text": "Compliance has no current results. Map the company papers before deciding.", "ref": "compliance"})
    elif comp["pending"]:
        gaps.append({"kind": "compliance", "text": f"{comp['pending']} of {comp['total']} mapped rows are awaiting review.", "ref": "compliance"})
    decisions = [{"decision": d["decision"], "rationale": d["rationale"], "override_reason": d["override_reason"], "decided_by": d["name"],
                  "decided_at": S._iso(d["decided_at"])}
                 for d in rows(c, """SELECT d.*, u.display_name AS name FROM decision d JOIN app_user u ON u.id = d.decided_by
                                     WHERE d.tender_id = :t ORDER BY d.decided_at""", t=tid)]
    return {"tender": S.tender(t), "deadlines": dl, "eligibility": {"counts": el["counts"], "assessed_on": el["assessed_on"],
                                                                    "items": el["items"][:300]},
            "conflicts": {"open": sum(1 for x in conf if x["status"] == "open"), "critical_open": len(crit), "total": len(conf)},
            "checklist": {"total": chk["total"], "done": chk["done"]},
            "reviews": {"total": rv["total"], "reviewed": rv["reviewed"], "pending_mandatory": rv["pending_mandatory"],
                        "disqualifying": rv["disqualifying"]},
            "amendments": {"open": am["open"], "total": am["total"]},
            "blockers": block, "gaps": gaps, "score_estimate": None, "decisions": decisions}


@router.get("/tenders/{tender_id}/brief")
def brief(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        return brief_for(c, _tender(c, tender_id))


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(go|no_go)$")
    rationale: str = Field(min_length=1, max_length=4000)
    override_reason: str | None = Field(default=None, max_length=2000)


@router.post("/tenders/{tender_id}/decision", status_code=201)
def decide(tender_id: str, body: DecisionIn, request: Request, p: Principal = Depends(permission("decision.record"))):
    """FR-28: only a person with decision.record (Manager) records it. A go is refused while a critical conflict is open
    (FR-25) and, unless an override reason is given, while a mandatory criterion is not met or unknown."""
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        t = one(c, "SELECT * FROM tender WHERE id = :t FOR UPDATE", t=tender_id)
        if t["state"] != "go_no_go_pending":
            raise ApiError(409, "E_CONFLICT_STATE", "Ask for a go/no-go decision first (the tender must be waiting for one)")
        b = brief_for(c, t)
        override = (body.override_reason or "").strip() or None
        if body.decision == "go":
            if b["conflicts"]["critical_open"]:
                raise ApiError(409, "E_CONFLICT_STATE", f"{b['conflicts']['critical_open']} critical conflict(s) are open; resolve them first")
            open_items = [x for x in b["blockers"] if x["kind"] == "eligibility"] + [g for g in b["gaps"] if g["kind"] == "eligibility"]
            if open_items and not (override and len(override) >= 10):
                raise ApiError(409, "E_CONFLICT_STATE", f"{len(open_items)} mandatory criteria are not met or unknown; "
                                                         "give an override reason of at least 10 characters to go ahead")
        d = one(c, """INSERT INTO decision (organization_id, tender_id, decision, rationale, override_reason, decided_by, snapshot)
                      VALUES (:o, :t, :d, :r, :ov, :u, CAST(:s AS jsonb)) RETURNING id, decided_at""",
                o=p.org_id, t=t["id"], d=body.decision, r=body.rationale.strip(), ov=override, u=p.user_id,
                s=json.dumps(b, default=str))
        record(c, p.org_id, ("user", p.user_id), "decision.record", "tender", t["id"], before={"state": t["state"]},
               after={"decision": body.decision, "decision_id": str(d["id"]), "override": bool(override),
                      "blockers": len(b["blockers"]), "gaps": len(b["gaps"])}, trace_id=request.state.trace_id)
        n = _move(c, p, t, "in_preparation" if body.decision == "go" else "no_go", body.rationale.strip(), None, request.state.trace_id)
    return {"decision_id": str(d["id"]), "decision": body.decision, "decided_at": S._iso(d["decided_at"]), "tender": S.tender(n)}
