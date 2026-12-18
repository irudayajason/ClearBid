"""Corrigenda and document versions (P4-04, FR-22, decision D-010, contract 1.9.0).

GET  /tenders/{id}/amendments           amendments from the tender's corrigenda, with the requirements each one touches
POST /amendments/{id}/acknowledge       a person has read an amendment against its items (and may apply a date change)
GET  /document-versions/{id}/changes    requirements removed, added and changed against the version it supersedes
"""
import uuid

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from .. import versions
from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, permission
from .core import _tender, _version, assert_open

router = APIRouter()


def amendment_out(r: dict, links: list[dict]) -> dict:
    out = dict(r["payload"])
    out.update(status=r["status"], note=r["note"], row_version=r["row_version"],
               affected=[{"requirement_id": str(l["requirement_id"]), "basis": l["basis"], "score": float(l["score"])} for l in links])
    return out


@router.get("/tenders/{tender_id}/amendments")
def list_amendments(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        ams = rows(c, """SELECT a.* FROM amendment a WHERE a.tender_id = :t AND NOT a.is_superseded
                         ORDER BY a.created_at, a.payload->'sources'->0->>'page', a.payload->>'serial'""", t=tender_id)
        links = rows(c, """SELECT l.* FROM amendment_link l JOIN requirement r ON r.id = l.requirement_id AND NOT r.is_superseded
                           WHERE l.amendment_id = ANY(CAST(:ids AS uuid[])) ORDER BY l.score DESC""", ids=[str(a["id"]) for a in ams])
    by = {}
    for l in links:
        by.setdefault(str(l["amendment_id"]), []).append(l)
    return [amendment_out(a, by.get(str(a["id"]), [])) for a in ams]


class AckIn(BaseModel):
    status: str = "acknowledged"
    note: str | None = Field(default=None, max_length=2000)
    row_version: int | None = None
    apply_date: bool = False


@router.post("/amendments/{amendment_id}/acknowledge")
def acknowledge(amendment_id: str, body: AckIn, request: Request, p: Principal = Depends(permission("requirement.review"))):
    """D-010: mark an amendment read (or open again). With apply_date, a date change also moves the tender's date;
    the old and new dates are in the audit event (date history, FR-38)."""
    if body.status not in ("open", "acknowledged"):
        raise ApiError(422, "E_VALIDATION", "Unknown status", errors=[{"loc": ["status"], "msg": "open or acknowledged"}])
    try:
        uuid.UUID(amendment_id)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Amendment not found")
    with request.app.state.db.org(p.org_id) as c:
        a = one(c, "SELECT * FROM amendment WHERE id = :i FOR UPDATE", i=amendment_id)
        if not a:
            raise ApiError(404, "E_NOT_FOUND", "Amendment not found")
        if a["is_superseded"]:
            raise ApiError(409, "E_CONFLICT_STATE", "This amendment was replaced by a newer reading of the corrigendum; reload")
        assert_open(one(c, "SELECT state, purged_at FROM tender WHERE id = :t", t=a["tender_id"]))
        if body.row_version is not None and body.row_version != a["row_version"]:
            raise ApiError(409, "E_STALE_VERSION", "Someone changed this amendment since you opened it; reload and try again")
        date_change = None
        if body.apply_date:
            n = a["payload"].get("normalized") or {}
            if a["kind"] != "date_change" or n.get("field") not in ("submission_at", "opening_at", "prebid_at") or not n.get("value"):
                raise ApiError(422, "E_VALIDATION", "Only a date change with a date can be applied")
            col = n["field"]
            t = one(c, f"SELECT {col} AS old FROM tender WHERE id = :t FOR UPDATE", t=a["tender_id"])
            new = one(c, f"""UPDATE tender SET {col} = CAST(:v AS timestamp) AT TIME ZONE 'Asia/Kolkata', row_version = row_version + 1
                             WHERE id = :t RETURNING {col} AS new""", v=str(n["value"]), t=a["tender_id"])
            date_change = {"field": col, "before": t["old"].isoformat() if t["old"] else None, "after": new["new"].isoformat()}
            record(c, p.org_id, ("user", p.user_id), "tender.date_change", "tender", a["tender_id"],
                   before={col: date_change["before"]}, after={col: date_change["after"], "amendment_id": amendment_id},
                   trace_id=request.state.trace_id)
        note = (body.note or "").strip() or None
        r = one(c, """UPDATE amendment SET status = :s, note = :n, row_version = row_version + 1,
                      acknowledged_by = CASE WHEN :s = 'open' THEN NULL ELSE CAST(:u AS uuid) END,
                      acknowledged_at = CASE WHEN :s = 'open' THEN NULL ELSE now() END WHERE id = :i RETURNING *""",
                s=body.status, n=note, u=p.user_id, i=amendment_id)
        record(c, p.org_id, ("user", p.user_id), "amendment.acknowledge", "amendment", amendment_id,
               before={"status": a["status"], "note": a["note"]}, after={"status": body.status, "note": note, "date_change": date_change},
               trace_id=request.state.trace_id)
        links = rows(c, """SELECT l.* FROM amendment_link l JOIN requirement q ON q.id = l.requirement_id AND NOT q.is_superseded
                           WHERE l.amendment_id = :i ORDER BY l.score DESC""", i=amendment_id)
    return amendment_out(r, links)


@router.get("/document-versions/{id}/changes")
def version_changes(id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    """D-010: what changed in this version against the one it supersedes (or the previous version number)."""
    with request.app.state.db.org(p.org_id) as c:
        v = _version(c, id)
        prev = v["supersedes_version_id"] or (one(c, """SELECT id FROM document_version WHERE document_id = :d AND version_no < :n
                                                        ORDER BY version_no DESC LIMIT 1""", d=v["document_id"], n=v["version_no"]) or {}).get("id")
        if not prev:
            raise ApiError(404, "E_NOT_FOUND", "This is the first version of the document; there is nothing to compare")
        return versions.diff(c, str(prev), id)
