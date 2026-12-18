"""Compliance (P5, decision D-012, contract 1.11.0): the evidence library and its search (FR-26), products, mapping
requirements to evidence (FR-14, FR-15), compliance review and OEM confirmation (FR-16, FR-37), scoring scenarios
(FR-29) and exports (FR-30, FR-40).

POST /company/documents                 upload a company or product document (no tender); it is read and indexed
GET  /company/documents                 the library, with read and index status
GET  /company/search?q=                 full-text search over the library, with page and snippet
GET  /products, POST /products, POST /products/{id}
POST /tenders/{id}/compliance-runs      retrieve passages for each requirement and queue map_compliance for the worker
GET  /tenders/{id}/compliance-results   current results with evidence, review, OEM and staleness
POST /compliance-results/{id}/review    approve, correct (status, remark) or reject; If-Match; feedback recorded
POST /compliance-results/oem            request or confirm OEM sign-off for several results; confirm needs the OEM document
POST /tenders/{id}/score-scenarios      QCBS or L1 scores and the price to win, only from a reviewed scoring rule
POST /tenders/{id}/exports/{kind}       compliance_xlsx, compliance_docx or json_bundle
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Header, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from .. import exports, library, scoring, serialize as S, sorting
from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, permission
from .changes import amendment_out
from .core import DV_SQL, _checklist, _conflict, _tender, assert_open, queue_job, requirements_for

router = APIRouter()
LIBRARY_DOC_TYPES = {"company_document", "product_document"}
MAP_CATEGORIES = ("technical", "scope", "bom")


def _uuid(v: str, what: str):
    try:
        uuid.UUID(v)
    except (ValueError, TypeError):
        raise ApiError(404, "E_NOT_FOUND", f"{what} not found")


# ---------------------------------------------------------------- library and products

@router.post("/company/documents", status_code=201)
async def upload_library_document(request: Request, response: Response, file: UploadFile = File(...),
                                  doc_type: str = Form("company_document"), product_id: str | None = Form(None),
                                  folder: str | None = Form(None), tender_id: str | None = Form(None),
                                  p: Principal = Depends(permission("company.manage"))):
    """D-018: `folder` is the file's path inside a folder the person chose (sorted by rules into a category);
    `tender_id` also gathers the document for that tender."""
    st = request.app.state
    if doc_type not in LIBRARY_DOC_TYPES:
        raise ApiError(422, "E_VALIDATION", "Library documents are company_document or product_document")
    data = await file.read(st.settings.max_upload_mb * 2**20 + 1)
    if len(data) > st.settings.max_upload_mb * 2**20:
        raise ApiError(413, "E_TOO_LARGE", f"Files over {st.settings.max_upload_mb} MB are not accepted")
    if not data:
        raise ApiError(422, "E_CORRUPT", "The file is empty")
    from ..storage import sniff
    name = (file.filename or "upload").replace("\\", "/").split("/")[-1][:255]
    folder = "/".join(x for x in (folder or "").replace("\\", "/").split("/")[:-1] if x and x not in (".", ".."))[:500] or None
    category, _why = sorting.classify(name, folder)
    mime = sniff(data, name)
    sha, key = st.files.put(data)
    with st.db.org(p.org_id) as c:
        if tender_id:
            _tender(c, tender_id)
        if product_id:
            _uuid(product_id, "Product")
            if not one(c, "SELECT 1 FROM product WHERE id = :p", p=product_id):
                raise ApiError(404, "E_NOT_FOUND", "Product not found")
        dup = one(c, DV_SQL + " WHERE d.tender_id IS NULL AND v.sha256 = :h ORDER BY v.uploaded_at LIMIT 1", h=sha)
        if dup:
            response.status_code = 200
            if tender_id:
                _link(c, p, tender_id, str(dup["document_id"]))
            return {**S.document_version(dup), "duplicate": True}
        doc = one(c, """INSERT INTO document (organization_id, tender_id, doc_type, display_name, product_id, category, folder, category_source)
                        VALUES (:o, NULL, :dt, :n, :p, :cat, :f, 'rules') RETURNING id""",
                  o=p.org_id, dt=doc_type, n=name, p=product_id, cat=category, f=folder)
        v = one(c, """INSERT INTO document_version (organization_id, document_id, version_no, filename, sha256, storage_key, mime_type, size_bytes,
                      uploaded_by) VALUES (:o, :d, 1, :f, :h, :k, :m, :s, :u) RETURNING id""",
                o=p.org_id, d=doc["id"], f=name, h=sha, k=key, m=mime, s=len(data), u=p.user_id)
        meta = S.document_version(one(c, DV_SQL + " WHERE v.id = :v", v=v["id"]))
        record(c, p.org_id, ("user", p.user_id), "document.upload", "document_version", v["id"],
               after={"doc_type": doc_type, "sha256": sha, "size_bytes": len(data), "product_id": product_id, "library": True},
               trace_id=request.state.trace_id)
        if tender_id:
            _link(c, p, tender_id, str(doc["id"]))
        if mime == "application/pdf":
            queue_job(c, p.org_id, None, "parse_document", {"document_version_ids": [meta["document_version_id"]]},
                      f"parse-{meta['document_version_id']}", ("user", p.user_id), request.state.trace_id)
    return {**meta, "category": category, "folder": folder}


def _link(c, p: Principal, tender_id: str, document_id: str) -> None:
    c.execute(text("""INSERT INTO tender_library_link (tender_id, document_id, organization_id, linked_by) VALUES (:t, :d, :o, :u)
                      ON CONFLICT DO NOTHING"""), {"t": tender_id, "d": document_id, "o": p.org_id, "u": p.user_id})


@router.get("/company/documents")
def library_documents(request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        rs = rows(c, DV_SQL.replace("SELECT v.*, d.tender_id, d.doc_type",
                                    "SELECT v.*, d.tender_id, d.doc_type, d.product_id, d.category, d.folder, d.valid_to, d.category_source")
                  + """ WHERE d.tender_id IS NULL ORDER BY v.uploaded_at DESC""")
        links: dict[str, list[str]] = {}
        for r in rows(c, "SELECT document_id, tender_id FROM tender_library_link"):
            links.setdefault(str(r["document_id"]), []).append(str(r["tender_id"]))
        parsed = {str(r["v"]) for r in rows(c, """SELECT DISTINCT cd.document_version_id AS v FROM canonical_document cd
                                                 JOIN document_version v ON v.id = cd.document_version_id JOIN document d ON d.id = v.document_id
                                                 WHERE d.tender_id IS NULL""")}
        chunks = {str(r["v"]): r["n"] for r in rows(c, "SELECT document_version_id AS v, count(*) AS n FROM evidence_chunk GROUP BY 1")}
    return [{**S.document_version(r), "product_id": str(r["product_id"]) if r["product_id"] else None,
             "parsed": str(r["id"]) in parsed, "passages": chunks.get(str(r["id"]), 0),
             "category": r["category"] or "other", "folder": r["folder"], "category_source": r["category_source"],
             "valid_to": r["valid_to"].isoformat() if r["valid_to"] else None,
             "tender_ids": links.get(str(r["document_id"]), [])} for r in rs]


@router.get("/company/search")
def library_search(request: Request, q: str = "", p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        return library.search(c, q[:300])


class ProductIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    oem: str | None = Field(default=None, max_length=200)
    model: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)


def product_out(r: dict, docs: int = 0) -> dict:
    return {"product_id": str(r["id"]), "name": r["name"], "oem": r["oem"], "model": r["model"], "category": r["category"],
            "notes": r["notes"], "is_active": r["is_active"], "row_version": r["row_version"], "documents": docs}


@router.get("/products")
def list_products(request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        n = {str(r["product_id"]): r["n"] for r in rows(c, "SELECT product_id, count(*) AS n FROM document WHERE product_id IS NOT NULL GROUP BY 1")}
        return [product_out(r, n.get(str(r["id"]), 0)) for r in rows(c, "SELECT * FROM product WHERE is_active ORDER BY lower(name), model")]


@router.post("/products", status_code=201)
def create_product(body: ProductIn, request: Request, p: Principal = Depends(permission("company.manage"))):
    with request.app.state.db.org(p.org_id) as c:
        if one(c, "SELECT 1 FROM product WHERE lower(name) = lower(:n) AND lower(coalesce(model, '')) = lower(coalesce(:m, ''))", n=body.name, m=body.model):
            raise ApiError(409, "E_CONFLICT_STATE", "A product with this name and model already exists")
        r = one(c, """INSERT INTO product (organization_id, name, oem, model, category, notes, created_by)
                      VALUES (:o, :n, :oem, :m, :cat, :nt, :u) RETURNING *""",
                o=p.org_id, n=body.name.strip(), oem=body.oem, m=body.model, cat=body.category, nt=body.notes, u=p.user_id)
        record(c, p.org_id, ("user", p.user_id), "product.create", "product", r["id"], after=body.model_dump(), trace_id=request.state.trace_id)
    return product_out(r)


# ---------------------------------------------------------------- mapping

class RunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject_type: Literal["product", "company"]
    subject_id: str | None = None
    categories: list[str] = Field(default_factory=lambda: list(MAP_CATEGORIES), max_length=12)
    requirement_ids: list[str] | None = Field(default=None, max_length=2000)


@router.post("/tenders/{tender_id}/compliance-runs", status_code=202)
def start_mapping(tender_id: str, body: RunIn, request: Request, p: Principal = Depends(permission("analysis.start"))):
    with request.app.state.db.org(p.org_id) as c:
        t = _tender(c, tender_id)
        c.execute(text("SELECT 1 FROM tender WHERE id = :t FOR UPDATE"), {"t": t["id"]})
        t = _tender(c, tender_id)
        assert_open(t)
        active = one(c, """SELECT * FROM job WHERE tender_id = :t AND job_type = 'map_compliance'
                           AND state IN ('queued', 'leased', 'running') ORDER BY created_at DESC LIMIT 1""", t=t["id"])
        if active:
            opts = active["input"].get("options", {})
            key = body.subject_id if body.subject_type == "product" else p.org_id
            if opts.get("subject", {}).get("id") == key and opts.get("selection") == body.model_dump():
                return JSONResponse(S.job(active), status_code=202)
            raise ApiError(409, "E_CONFLICT_STATE", "A compliance mapping run is already in progress for this tender")
        linked = []
        if body.subject_type == "product":
            if not body.subject_id:
                raise ApiError(422, "E_VALIDATION", "Choose the product to map against")
            _uuid(body.subject_id, "Product")
            prod = one(c, "SELECT * FROM product WHERE id = :p", p=body.subject_id)
            if not prod:
                raise ApiError(404, "E_NOT_FOUND", "Product not found")
            subject = {"type": "product", "id": str(prod["id"]), "name": prod["name"] + (f" {prod['model']}" if prod["model"] else "")}
            vids = [str(r["id"]) for r in rows(c, """SELECT v.id FROM document_version v JOIN document d ON d.id = v.document_id
                                                    WHERE d.product_id = :p""", p=body.subject_id)]
        else:
            subject = {"type": "company", "id": p.org_id, "name": "Our company"}
            linked = [str(r["vid"]) for r in rows(c, """SELECT DISTINCT ON (d.id) v.id AS vid FROM tender_library_link l
                    JOIN document d ON d.id = l.document_id JOIN document_version v ON v.document_id = d.id
                    WHERE l.tender_id = :t AND d.doc_type = 'company_document' ORDER BY d.id, v.version_no DESC""", t=t["id"])]
            vids = linked or [str(r["id"]) for r in rows(c, """SELECT DISTINCT ON (d.id) v.id FROM document_version v
                    JOIN document d ON d.id = v.document_id WHERE d.tender_id IS NULL AND d.doc_type = 'company_document'
                    ORDER BY d.id, v.version_no DESC""")]
        indexed = [str(r["v"]) for r in rows(c, "SELECT DISTINCT document_version_id AS v FROM evidence_chunk WHERE document_version_id = ANY(CAST(:v AS uuid[]))", v=vids)]
        if linked and len(indexed) < len(linked):
            raise ApiError(409, "E_CONFLICT_STATE", f"{len(linked) - len(indexed)} linked company file(s) are not searchable yet. Check their status under Evidence.")
        if not indexed:
            raise ApiError(409, "E_CONFLICT_STATE", "None of this subject's documents has been read yet; upload them and wait for reading to finish")
        reqs = rows(c, """SELECT id, text, category, modality, normalized FROM requirement WHERE tender_id = :t AND NOT is_superseded
                          AND review_status <> 'rejected' AND modality <> 'not_stated' AND category = ANY(:cats)
                          AND (CAST(:ids AS uuid[]) IS NULL OR id = ANY(CAST(:ids AS uuid[]))) ORDER BY order_key NULLS LAST LIMIT 2000""",
                    t=t["id"], cats=body.categories, ids=body.requirement_ids)
        if not reqs:
            raise ApiError(409, "E_CONFLICT_STATE", "No requirements in the chosen categories")
        items, used = [], set()
        for r in reqs:
            cands = library.retrieve(c, r["text"], indexed)
            used |= {x["document_version_id"] for x in cands}
            items.append({"requirement_id": str(r["id"]), "text": r["text"][:2000], "category": r["category"], "modality": r["modality"],
                          "normalized": r["normalized"], "candidates": [{k: v for k, v in x.items() if k != "rank"} for x in cands]})
        j, _ = queue_job(c, p.org_id, t["id"], "map_compliance",
                         {"document_version_ids": sorted(used), "requirement_ids": [i["requirement_id"] for i in items],
                          "options": {"subject": subject, "items": items, "selection": body.model_dump()}},
                         f"compliance-{tender_id}-{uuid.uuid4()}", ("user", p.user_id), request.state.trace_id)
    return JSONResponse(S.job(j), status_code=202)


def results_for(c, tender_id: str) -> list[dict]:
    rs = rows(c, """SELECT r.*, q.is_superseded AS req_superseded FROM compliance_result r JOIN requirement q ON q.id = r.requirement_id
                    WHERE r.tender_id = :t AND NOT r.is_superseded ORDER BY q.order_key NULLS LAST, r.created_at""", t=tender_id)
    ev = rows(c, "SELECT * FROM evidence_ref WHERE owner_type = 'compliance_result' AND owner_id = ANY(CAST(:ids AS uuid[])) ORDER BY id",
              ids=[str(r["id"]) for r in rs])
    by = {}
    for e in ev:
        by.setdefault(str(e["owner_id"]), []).append({"document_version_id": str(e["document_version_id"]), "page": e["page"], "bbox": e["bbox"],
                                                     "block_id": e["block_id"], "table_id": e["table_id"], "row": e["row_no"], "quote": e["quote"],
                                                     "verification": e["verification"], "source_url": None})
    return [{"result_id": str(r["id"]), "requirement_id": str(r["requirement_id"]), "subject": {"type": r["subject_type"], "id": str(r["subject_id"])},
             "status": r["status"], "response_code": r["response_code"], "evidence": by.get(str(r["id"]), []), "remark_draft": r["remark"],
             "reasoning": r["reasoning"], "confidence": float(r["confidence"]), "needs_review": r["needs_review"], "review_status": r["review_status"],
             "run_id": str(r["run_id"]), "reviewed_value": r["reviewed_value"], "oem_state": r["oem_state"],
             "oem_document_version_id": str(r["oem_document_version_id"]) if r["oem_document_version_id"] else None,
             "stale": bool(r["req_superseded"]), "row_version": r["row_version"]} for r in rs]


@router.get("/tenders/{tender_id}/compliance-results")
def list_results(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        return results_for(c, tender_id)


class ComplianceReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["approve", "correct", "reject"]
    status: Literal["compliant", "partially_compliant", "non_compliant", "insufficient_evidence", "not_applicable"] | None = None
    remark: str | None = Field(default=None, max_length=2000)
    reason_code: Literal["none", "wrong_value", "wrong_category", "missed_item", "false_item", "bad_evidence", "parse_error", "ocr_error", "other"] = "none"
    comment: str | None = Field(default=None, max_length=2000)


@router.post("/compliance-results/{result_id}/review", status_code=201)
def review_result(result_id: str, body: ComplianceReviewIn, request: Request, if_match: str | None = Header(None),
                  p: Principal = Depends(permission("compliance.review"))):
    if not if_match:
        raise ApiError(428, "E_PRECONDITION_REQUIRED", "If-Match with the result's row version is required")
    if body.action == "correct" and not (body.status or (body.remark or "").strip()):
        raise ApiError(422, "E_VALIDATION", "A correction changes the status or the remark")
    if body.action in ("correct", "reject") and body.reason_code == "none":
        raise ApiError(422, "E_VALIDATION", "Give a reason code", errors=[{"loc": ["reason_code"], "msg": "not none"}])
    _uuid(result_id, "Result")
    with request.app.state.db.org(p.org_id) as c:
        r = one(c, "SELECT * FROM compliance_result WHERE id = :i FOR UPDATE", i=result_id)
        if not r:
            raise ApiError(404, "E_NOT_FOUND", "Result not found")
        if r["is_superseded"]:
            raise ApiError(409, "E_CONFLICT_STATE", "This result was replaced by a newer mapping; review the current one")
        assert_open(one(c, "SELECT state, purged_at FROM tender WHERE id = :t", t=r["tender_id"]))
        if str(r["row_version"]) != if_match.removeprefix("W/").strip('"'):
            raise ApiError(409, "E_STALE_VERSION", "Someone changed this result since you opened it; reload and try again")
        new_status = body.status or r["status"]
        if body.action == "correct" and new_status == "compliant":
            n_ev = one(c, """SELECT count(*) AS n FROM evidence_ref WHERE owner_type = 'compliance_result' AND owner_id = :i
                             AND verification IN ('verbatim', 'normalized', 'ocr_fuzzy', 'human')""", i=result_id)["n"]
            if not n_ev:
                raise ApiError(409, "E_CONFLICT_STATE", "Compliant needs a verified quote; this result has none")
        rv = {"status": new_status, "remark": (body.remark or "").strip() or r["remark"]} if body.action == "correct" else None
        status = {"approve": "approved", "correct": "corrected", "reject": "rejected"}[body.action]
        upd = one(c, """UPDATE compliance_result SET review_status = :s, reviewed_value = CAST(:rv AS jsonb), needs_review = false,
                        reviewed_by = :u, reviewed_at = now(), row_version = row_version + 1 WHERE id = :i RETURNING row_version""",
                  s=status, rv=json.dumps(rv) if rv else None, u=p.user_id, i=result_id)
        f = one(c, """INSERT INTO feedback (organization_id, target_type, target_id, action, before, after, reason_code, comment, reviewer_id, run_id)
                      VALUES (:o, 'compliance_result', :t, :a, CAST(:b AS jsonb), CAST(:af AS jsonb), :rc, :cm, :u, :run) RETURNING id""",
                o=p.org_id, t=result_id, a=body.action, b=json.dumps({"status": r["status"], "remark": r["remark"]}),
                af=json.dumps(rv) if rv else None, rc=body.reason_code, cm=body.comment, u=p.user_id, run=r["run_id"])
        record(c, p.org_id, ("user", p.user_id), f"compliance.review.{body.action}", "compliance_result", result_id,
               before={"review_status": r["review_status"], "row_version": r["row_version"]},
               after={"review_status": status, "row_version": upd["row_version"], "feedback_id": str(f["id"])}, trace_id=request.state.trace_id)
    return JSONResponse({"result_id": result_id, "review_status": status, "row_version": upd["row_version"], "reviewed_value": rv}, status_code=201,
                        headers={"ETag": str(upd["row_version"])})


class OemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    result_ids: list[str] = Field(min_length=1, max_length=500)
    action: Literal["request", "confirm", "clear"]
    document_version_id: str | None = None
    note: str | None = Field(default=None, max_length=2000)


@router.post("/compliance-results/oem")
def oem(body: OemIn, request: Request, p: Principal = Depends(permission("compliance.review"))):
    """FR-37: request OEM sign-off on several results, or link the OEM's reply (a document of type oem_confirmation in
    the same tender) to them. The reply is an immutable document version; an item without one stays pending."""
    for i in body.result_ids:
        _uuid(i, "Result")
    with request.app.state.db.org(p.org_id) as c:
        rs = rows(c, "SELECT * FROM compliance_result WHERE id = ANY(CAST(:ids AS uuid[])) AND NOT is_superseded FOR UPDATE", ids=body.result_ids)
        if len(rs) != len(set(body.result_ids)):
            raise ApiError(404, "E_NOT_FOUND", "Some results were not found or were replaced by a newer mapping")
        if len({str(r["tender_id"]) for r in rs}) != 1:
            raise ApiError(422, "E_VALIDATION", "All results must belong to one tender")
        assert_open(one(c, "SELECT state, purged_at FROM tender WHERE id = :t", t=rs[0]["tender_id"]))
        doc = None
        if body.action == "confirm":
            if not body.document_version_id:
                raise ApiError(422, "E_VALIDATION", "Attach the OEM's confirmation: upload it to the tender as an OEM confirmation, then choose it")
            _uuid(body.document_version_id, "Document version")
            doc = one(c, DV_SQL + " WHERE v.id = :v", v=body.document_version_id)
            if not doc or str(doc["tender_id"]) != str(rs[0]["tender_id"]) or doc["doc_type"] != "oem_confirmation":
                raise ApiError(422, "E_VALIDATION", "The confirmation must be an OEM confirmation document of this tender")
        state = {"request": "pending", "confirm": "confirmed", "clear": "none"}[body.action]
        for r in rs:
            c.execute(text(
                """UPDATE compliance_result SET oem_state = :s, oem_document_version_id = :d, oem_note = :n, row_version = row_version + 1
                   WHERE id = :i"""), {"s": state, "d": body.document_version_id if doc else None, "n": (body.note or "").strip() or None, "i": r["id"]})
            record(c, p.org_id, ("user", p.user_id), f"compliance.oem.{body.action}", "compliance_result", r["id"],
                   before={"oem_state": r["oem_state"]}, after={"oem_state": state, "document_version_id": body.document_version_id if doc else None},
                   trace_id=request.state.trace_id)
    return {"updated": len(rs), "oem_state": state}


# ---------------------------------------------------------------- scoring and exports

class Bidder(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    technical: float = Field(ge=0)
    price: float = Field(gt=0)


class ScoreIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["qcbs", "l1"] = "qcbs"
    commercial_weight: float | None = Field(default=None, gt=0, lt=1)
    bidders: list[Bidder] = Field(min_length=1, max_length=50)
    rule_requirement_id: str
    ours: str | None = None


@router.post("/tenders/{tender_id}/score-scenarios")
def score(tender_id: str, body: ScoreIn, request: Request, p: Principal = Depends(permission("price.view"))):
    """FR-29: only from a scoring rule a person has approved or corrected; an unverified rule blocks the calculation."""
    _uuid(body.rule_requirement_id, "Scoring rule")
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        rule = one(c, "SELECT * FROM requirement WHERE id = :i AND tender_id = :t AND NOT is_superseded", i=body.rule_requirement_id, t=tender_id)
        if not rule:
            raise ApiError(404, "E_NOT_FOUND", "Scoring rule not found in this tender")
        if rule["review_status"] not in ("approved", "corrected"):
            raise ApiError(409, "E_CONFLICT_STATE", "Review the scoring rule first; an unverified rule cannot be used for a calculation")
    bidders = [b.model_dump() for b in body.bidders]
    if len({b["name"] for b in bidders}) != len(bidders):
        raise ApiError(422, "E_VALIDATION", "Bidder names must be different")
    try:
        if body.method == "qcbs":
            if body.commercial_weight is None:
                raise ApiError(422, "E_VALIDATION", "QCBS needs the commercial weight X read from the tender")
            res = scoring.qcbs(bidders, body.commercial_weight)
        else:
            res = scoring.l1(bidders)
        win = scoring.price_to_win(bidders, body.ours, body.commercial_weight, body.method) if body.ours else None
    except ValueError as e:
        raise ApiError(422, "E_VALIDATION", str(e))
    return {"method": body.method, "commercial_weight": body.commercial_weight, "bidders": res, "ours": body.ours, "price_to_win": win,
            "rule_requirement_id": body.rule_requirement_id, "note": "Estimate from assumed marks and prices; the buyer's evaluation decides."}


def bundle(c, contracts, t: dict) -> dict:
    tid = str(t["id"])
    out = {"schema_version": "1.0.0", "exported_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"), "tender": S.tender(t),
           "requirements": requirements_for(c, tid),
           "compliance_results": results_for(c, tid),
           "conflicts": [_conflict(r) for r in rows(c, "SELECT * FROM conflict WHERE tender_id = :t AND NOT is_superseded", t=tid)],
           "checklist": [_checklist(r) for r in rows(c, "SELECT * FROM checklist_item WHERE tender_id = :t AND NOT is_superseded", t=tid)],
           "amendments": [amendment_out(r, []) for r in rows(c, "SELECT * FROM amendment WHERE tender_id = :t AND NOT is_superseded", t=tid)]}
    errs = contracts.errors("tender", out["tender"])
    for key, schema in (("requirements", "extracted-requirement"), ("compliance_results", "compliance-result"), ("conflicts", "conflict-record"),
                        ("checklist", "checklist-item"), ("amendments", "amendment")):
        for item in out[key]:
            errs += contracts.errors(schema, item)
    if errs:
        raise ApiError(500, "E_INTERNAL", "The export does not match the published schemas", errors=errs[:5])
    return out


@router.post("/tenders/{tender_id}/exports/{kind}")
def export(tender_id: str, kind: str, request: Request, only_reviewed: bool = False, p: Principal = Depends(permission("export.create"))):
    if kind not in ("compliance_xlsx", "compliance_docx", "json_bundle"):
        raise ApiError(404, "E_NOT_FOUND", "Unknown export")
    with request.app.state.db.org(p.org_id) as c:
        t = _tender(c, tender_id)
        tender = S.tender(t)
        name = (t["reference"] or tender_id[:8]).replace("/", "-")
        if kind == "json_bundle":
            body = json.dumps(bundle(c, request.app.state.contracts, t), default=str).encode()
            media, fname, warns, n = "application/json", f"tender-{name}.json", [], None
        else:
            rs = exports.sheet_rows(c, tender_id, only_reviewed)
            warns = exports.warnings(rs)
            n = len(rs)
            if kind == "compliance_xlsx":
                body = exports.xlsx(tender, rs, warns)
                media, fname = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"compliance-{name}.xlsx"
            else:
                body = exports.docx(tender, rs, warns)
                media, fname = "application/vnd.openxmlformats-officedocument.wordprocessingml.document", f"compliance-{name}.docx"
        record(c, p.org_id, ("user", p.user_id), "export.create", "tender", tender_id,
               after={"kind": kind, "rows": n, "warnings": len(warns), "only_reviewed": only_reviewed}, trace_id=request.state.trace_id)
    return Response(body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{fname}"', "X-Export-Warnings": str(len(warns)),
                                                      "X-Export-Rows": str(n if n is not None else ""), "Access-Control-Expose-Headers": "X-Export-Warnings, X-Export-Rows"})
