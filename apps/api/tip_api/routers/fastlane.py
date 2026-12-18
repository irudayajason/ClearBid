"""The upload fast lane (D-016): what is known about a document seconds after upload, before the full read.

GET  /tenders/{id}/document-summaries     per document version: detected type, facts from the text layer, AI summary
POST /document-versions/{id}/type         "Mark as": a person sets the document type; it is never changed again by code

The worker's triage_document job reads the first pages' text layer. The document type comes from fixed rules (model
only when the rules find nothing). Tender facts (bid number, buyer, dates) come from code with a page and a quote; they
fill the tender's empty fields only, never a value a person typed. The AI summary is labelled as AI and is shown for
orientation; nothing is decided from it.
"""
import json

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, permission
from .core import DOC_TYPES, _tender, assert_open

router = APIRouter()
COLUMN = {"reference": "reference", "buyer": "buyer", "title": "title", "submission_at": "submission_at",
          "opening_at": "opening_at", "prebid_at": "prebid_at"}
DATES = {"submission_at", "opening_at", "prebid_at"}


def apply_summary(c, j: dict, s: dict, run_id: str, allowed: set[str]) -> None:
    vid = s["document_version_id"]
    if allowed and vid not in allowed:
        raise ApiError(422, "E_SCHEMA_INVALID", "Summary is for a document version this job did not process")
    v = one(c, """SELECT v.id, v.document_id, d.tender_id, d.type_source, d.doc_type FROM document_version v
                  JOIN document d ON d.id = v.document_id WHERE v.id::text = :v""", v=vid)
    if not v:
        raise ApiError(422, "E_SCHEMA_INVALID", "Summary cites an unknown document version")
    c.execute(text("""INSERT INTO document_summary (document_version_id, organization_id, payload, run_id) VALUES (:v, :o, CAST(:p AS jsonb), :r)
                      ON CONFLICT (document_version_id) DO UPDATE SET payload = EXCLUDED.payload, run_id = EXCLUDED.run_id, created_at = now()"""),
              {"v": vid, "o": j["organization_id"], "p": json.dumps(s), "r": run_id})
    actor = ("worker", "fast-lane")
    if v["type_source"] == "pending" and s.get("detected_type") in DOC_TYPES:
        c.execute(text("UPDATE document SET doc_type = :t, type_source = 'detected' WHERE id = :d"), {"t": s["detected_type"], "d": v["document_id"]})
        record(c, str(j["organization_id"]), actor, "document.type_detected", "document", v["document_id"],
               before={"doc_type": v["doc_type"]}, after={"doc_type": s["detected_type"], "basis": s.get("type_basis")})
    if not v["tender_id"]:
        return
    t = one(c, "SELECT * FROM tender WHERE id = :t", t=v["tender_id"])
    filled = {}
    for f in s.get("facts") or []:
        col = COLUMN.get(f["field"])
        if not col or col in filled:
            continue
        val = f.get("normalized") or f["value"]
        if col == "title":
            if not t["title_auto"]:
                continue
            c.execute(text("UPDATE tender SET title = :v, title_auto = false, row_version = row_version + 1 WHERE id = :t"),
                      {"v": val[:500], "t": t["id"]})
        elif t[col] is not None:
            continue                         # a value a person set (or an earlier fact) is kept
        elif col in DATES:
            c.execute(text(f"UPDATE tender SET {col} = CAST(:v AS timestamp) AT TIME ZONE 'Asia/Kolkata', row_version = row_version + 1 "
                           f"WHERE id = :t AND {col} IS NULL"), {"v": val, "t": t["id"]})
        elif col == "reference":
            if one(c, "SELECT 1 FROM tender WHERE reference = :r AND id <> :t", r=val, t=t["id"]):
                continue                     # another tender already has this bid number; a person decides
            c.execute(text("UPDATE tender SET reference = :v, row_version = row_version + 1 WHERE id = :t AND reference IS NULL"),
                      {"v": val[:200], "t": t["id"]})
        else:
            c.execute(text(f"UPDATE tender SET {col} = :v, row_version = row_version + 1 WHERE id = :t AND {col} IS NULL"),
                      {"v": val[:300], "t": t["id"]})
        filled[col] = {"value": val, "page": f["page"], "document_version_id": vid}
    if filled:
        record(c, str(j["organization_id"]), actor, "tender.autofill", "tender", t["id"], after=filled)


@router.get("/tenders/{tender_id}/document-summaries")
def summaries(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        rs = rows(c, """SELECT v.id, d.doc_type, d.type_source, s.payload FROM document_version v JOIN document d ON d.id = v.document_id
                        LEFT JOIN document_summary s ON s.document_version_id = v.id WHERE d.tender_id = :t ORDER BY v.uploaded_at""", t=tender_id)
    return [{"document_version_id": str(r["id"]), "doc_type": r["doc_type"], "type_source": r["type_source"], "summary": r["payload"]} for r in rs]


class TypeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    doc_type: str


@router.post("/document-versions/{version_id}/type")
def mark_as(version_id: str, body: TypeIn, request: Request, p: Principal = Depends(permission("document.upload"))):
    if body.doc_type not in DOC_TYPES:
        raise ApiError(422, "E_VALIDATION", "Unknown document type", errors=[{"loc": ["doc_type"], "msg": "not allowed"}])
    with request.app.state.db.org(p.org_id) as c:
        v = one(c, """SELECT v.document_id, d.tender_id, d.doc_type, d.type_source FROM document_version v JOIN document d ON d.id = v.document_id
                      WHERE v.id::text = :v""", v=version_id)
        if not v:
            raise ApiError(404, "E_NOT_FOUND", "Document version not found")
        if v["tender_id"]:
            assert_open(_tender(c, str(v["tender_id"])))
        c.execute(text("UPDATE document SET doc_type = :t, type_source = 'user' WHERE id = :d"), {"t": body.doc_type, "d": v["document_id"]})
        record(c, p.org_id, ("user", p.user_id), "document.type_set", "document", v["document_id"],
               before={"doc_type": v["doc_type"], "type_source": v["type_source"]}, after={"doc_type": body.doc_type},
               trace_id=request.state.trace_id)
    return {"document_version_id": version_id, "doc_type": body.doc_type, "type_source": "user"}
