"""Review service (P3-03; T-307 part; FR-16, FR-42, FR-43; decision D-002).

A review never changes the machine output (text, normalized value, sources). It sets review_status and, for a
correction, reviewed_value beside the original. The change, an audit event and a feedback record commit together.
Concurrency uses If-Match on the requirement's row_version: missing gives 428, stale gives 409.
"""
import json
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, permission
from .core import assert_open

router = APIRouter()
STATUS = {"approve": "approved", "correct": "corrected", "reject": "rejected"}


class ReviewIn(BaseModel):
    """What the reviewer decides. Who, where and when come from the session (D-002), never from the client."""
    model_config = ConfigDict(extra="forbid")   # unknown fields such as reviewer_id are refused, not ignored
    target_type: Literal["requirement", "compliance_result", "table", "conflict"] = "requirement"
    target_id: str
    action: Literal["approve", "correct", "reject", "add_missing"]
    after: dict | None = None
    reason_code: Literal["none", "wrong_value", "wrong_category", "missed_item", "false_item", "bad_evidence",
                         "parse_error", "ocr_error", "other"] = "none"
    comment: str | None = Field(default=None, max_length=2000)
    share_scope: Literal["organization", "de_identified_global"] = "organization"


def _iso(v):
    return v.isoformat().replace("+00:00", "Z") if v is not None else None


def feedback_out(f: dict) -> dict:
    return {"feedback_id": str(f["id"]), "organization_id": str(f["organization_id"]), "target_type": f["target_type"],
            "target_id": str(f["target_id"]), "action": f["action"], "before": f["before"], "after": f["after"],
            "reason_code": f["reason_code"], "comment": f["comment"], "reviewer_id": str(f["reviewer_id"]),
            "run_id": str(f["run_id"]) if f["run_id"] else None, "share_scope": f["share_scope"], "created_at": _iso(f["created_at"])}


def _version(if_match: str | None) -> int:
    if not if_match:
        raise ApiError(428, "E_PRECONDITION_REQUIRED", "If-Match with the item's row version is required")
    try:
        return int(if_match.removeprefix("W/").strip('"'))
    except ValueError:
        raise ApiError(422, "E_VALIDATION", "If-Match must be the row version number")


def _check(body: ReviewIn):
    if body.target_type != "requirement" or body.action == "add_missing":
        raise ApiError(422, "E_VALIDATION", "Only approve, correct and reject on requirements are supported in this release")
    if body.action == "correct":
        if not body.after or "value" not in body.after:
            raise ApiError(422, "E_VALIDATION", "A correction needs after.value", errors=[{"loc": ["after", "value"], "msg": "required"}])
        if body.reason_code == "none":
            raise ApiError(422, "E_VALIDATION", "A correction needs a reason code", errors=[{"loc": ["reason_code"], "msg": "not none"}])
    if body.action == "reject" and body.reason_code == "none":
        raise ApiError(422, "E_VALIDATION", "A rejection needs a reason code", errors=[{"loc": ["reason_code"], "msg": "not none"}])
    if body.action == "approve" and body.after is not None:
        raise ApiError(422, "E_VALIDATION", "Approve takes no new value; use correct")
    if body.after is not None and len(json.dumps(body.after)) > 10_000:
        raise ApiError(413, "E_TOO_LARGE", "The corrected value is too large")


@router.post("/reviews", status_code=201)
def submit_review(body: ReviewIn, request: Request, if_match: str | None = Header(None),
                  p: Principal = Depends(permission("requirement.review"))):
    _check(body)
    expected = _version(if_match)
    try:
        uuid.UUID(body.target_id)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Requirement not found")
    with request.app.state.db.org(p.org_id) as c:
        r = one(c, "SELECT * FROM requirement WHERE id = :i FOR UPDATE", i=body.target_id)
        if not r:
            raise ApiError(404, "E_NOT_FOUND", "Requirement not found")
        if r["is_superseded"]:
            raise ApiError(409, "E_CONFLICT_STATE", "This item was replaced by a newer analysis; review the current one")
        assert_open(one(c, "SELECT state, purged_at FROM tender WHERE id = :t", t=r["tender_id"]))
        if r["row_version"] != expected:
            raise ApiError(409, "E_STALE_VERSION", "Someone changed this item since you opened it; reload and try again")
        before = {"review_status": r["review_status"], "normalized": r["normalized"], "reviewed_value": r["reviewed_value"]}
        after = body.after if body.action == "correct" else ({"normalized": r["normalized"]} if body.action == "approve" else None)
        status = STATUS[body.action]
        upd = one(c, """UPDATE requirement SET review_status = :s, reviewed_value = CAST(:rv AS jsonb), needs_review = false,
                        reviewed_by = :u, reviewed_at = now(), row_version = row_version + 1 WHERE id = :i RETURNING row_version""",
                  s=status, rv=json.dumps(body.after) if body.action == "correct" else None, u=p.user_id, i=r["id"])
        f = one(c, """INSERT INTO feedback (organization_id, target_type, target_id, action, before, after, reason_code, comment,
                      reviewer_id, run_id, share_scope)
                      VALUES (:o, 'requirement', :t, :a, CAST(:b AS jsonb), CAST(:af AS jsonb), :rc, :cm, :u, :run, :sc) RETURNING *""",
                o=p.org_id, t=r["id"], a=body.action, b=json.dumps(before, default=str), af=json.dumps(after, default=str),
                rc=body.reason_code, cm=body.comment, u=p.user_id, run=r["run_id"], sc=body.share_scope)
        # Audit carries states and identifiers only; the values live in the feedback row (Document 03, audit rule).
        record(c, p.org_id, ("user", p.user_id), f"review.{body.action}", "requirement", r["id"],
               before={"review_status": r["review_status"], "row_version": r["row_version"]},
               after={"review_status": status, "row_version": upd["row_version"], "feedback_id": str(f["id"]),
                      "reason_code": body.reason_code}, trace_id=request.state.trace_id)
    return JSONResponse(feedback_out(f), status_code=201, headers={"ETag": str(upd["row_version"])})


@router.get("/tenders/{tender_id}/reviews")
def review_state(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    """Hub-side review state per current item (D-002): status, reviewed value, reviewer, row version for If-Match."""
    try:
        uuid.UUID(tender_id)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Tender not found")
    with request.app.state.db.org(p.org_id) as c:
        if not one(c, "SELECT 1 FROM tender WHERE id = :t", t=tender_id):
            raise ApiError(404, "E_NOT_FOUND", "Tender not found")
        rs = rows(c, """SELECT r.id, r.review_status, r.reviewed_value, r.reviewed_at, r.row_version, r.needs_review, r.reviewed_by,
                         u.display_name FROM requirement r LEFT JOIN app_user u ON u.id = r.reviewed_by
                         WHERE r.tender_id = :t AND NOT r.is_superseded ORDER BY r.order_key NULLS LAST, r.created_at""", t=tender_id)
    return [{"requirement_id": str(r["id"]), "review_status": r["review_status"], "reviewed_value": r["reviewed_value"],
             "reviewed_by": str(r["reviewed_by"]) if r["reviewed_by"] else None, "reviewed_by_name": r["display_name"],
             "reviewed_at": _iso(r["reviewed_at"]), "row_version": r["row_version"], "needs_review": r["needs_review"]} for r in rs]


@router.get("/requirements/{requirement_id}/history")
def review_history(requirement_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    """Every review of one item, oldest first, with the reviewer's name (FR-16: who changed what)."""
    try:
        uuid.UUID(requirement_id)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Requirement not found")
    with request.app.state.db.org(p.org_id) as c:
        if not one(c, "SELECT 1 FROM requirement WHERE id = :i", i=requirement_id):
            raise ApiError(404, "E_NOT_FOUND", "Requirement not found")
        fs = rows(c, """SELECT f.*, u.display_name FROM feedback f JOIN app_user u ON u.id = f.reviewer_id
                        WHERE f.target_type = 'requirement' AND f.target_id = :i ORDER BY f.created_at, f.id""", i=requirement_id)
    return [{**feedback_out(f), "reviewer_name": f["display_name"]} for f in fs]


def carry_over(c, tender_id, prev_runs: list[str], new_items: list[dict], org_id: str):
    """KI-17: keep an approved or corrected decision when a re-parse yields the same attribute with the same quote."""
    if not prev_runs or not new_items:
        return 0
    old = rows(c, """SELECT o.id, o.attribute, o.review_status, o.reviewed_value, o.reviewed_by, o.reviewed_at,
                       (SELECT min(e.quote) FROM evidence_ref e WHERE e.owner_type = 'requirement' AND e.owner_id = o.id) AS quote
                     FROM requirement o WHERE o.tender_id = :t AND o.run_id::text = ANY(:p)
                     AND o.review_status IN ('approved', 'corrected') ORDER BY o.reviewed_at""", t=tender_id, p=prev_runs)
    decided = {}
    for o in old:                                   # later decisions overwrite earlier ones
        decided[(o["attribute"], o["quote"])] = o
    n = 0
    for r in new_items:
        quote = min((s["quote"] for s in r["sources"]), default=None)
        o = decided.get((r.get("attribute"), quote))
        if not o or not r.get("attribute"):
            continue
        c.execute(text("""UPDATE requirement SET review_status = :s, reviewed_value = CAST(:rv AS jsonb), reviewed_by = :u,
                          reviewed_at = :at, needs_review = false WHERE id = :i"""),
                  {"s": o["review_status"], "rv": json.dumps(o["reviewed_value"]) if o["reviewed_value"] is not None else None,
                   "u": o["reviewed_by"], "at": o["reviewed_at"], "i": r["requirement_id"]})
        record(c, org_id, ("system", "review-carry-over"), "review.carried_over", "requirement", r["requirement_id"],
               after={"from_requirement": str(o["id"]), "review_status": o["review_status"]})
        n += 1
    return n
