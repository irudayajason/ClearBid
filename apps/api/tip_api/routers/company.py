"""Company evidence repository (FR-26; P6a facts, decision D-011; files and products follow in P5, D-012).

A record is one reusable fact with its validity: a year's turnover, the incorporation date, a certificate, a purchase
order, the staff count. The eligibility check (FR-27) compares tender criteria with these records. Records are never
deleted; a retired one is set inactive. Every change is audited.
"""
import json
import uuid
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, permission

router = APIRouter()
Kind = Literal["turnover", "net_worth", "incorporation", "registration", "certification", "purchase_order", "completion_certificate",
               "employee_count", "financial_statement", "other"]
NEEDS = {"turnover": ("amount", "period"), "net_worth": ("amount", "period"), "incorporation": ("date",),
         "purchase_order": ("amount", "date"), "completion_certificate": ("date",), "employee_count": ("count",)}


def _iso(v):
    return v.isoformat() if v is not None else None


def evidence_out(r: dict) -> dict:
    today = date.today()
    return {"evidence_id": str(r["id"]), "kind": r["kind"], "title": r["title"], "fact": r["fact"] or {},
            "document_version_id": str(r["document_version_id"]) if r["document_version_id"] else None, "page": r["page"],
            "valid_from": _iso(r["valid_from"]), "valid_to": _iso(r["valid_to"]), "tags": list(r["tags"] or []),
            "expired": bool(r["valid_to"] and r["valid_to"] < today), "is_active": r["is_active"], "row_version": r["row_version"],
            "product_id": str(r["product_id"]) if r.get("product_id") else None, "updated_at": _iso(r["updated_at"] or r["created_at"])}


class EvidenceIn(BaseModel):
    kind: Kind
    title: str = Field(min_length=1, max_length=300)
    fact: dict = Field(default_factory=dict)
    document_version_id: str | None = None
    page: int | None = Field(default=None, ge=1)
    valid_from: date | None = None
    valid_to: date | None = None
    tags: list[str] = Field(default_factory=list, max_length=20)
    product_id: str | None = None


def _check(kind: str, fact: dict, valid_from, valid_to):
    missing = [k for k in NEEDS.get(kind, ()) if fact.get(k) in (None, "")]
    if missing:
        raise ApiError(422, "E_VALIDATION", f"A {kind.replace('_', ' ')} record needs {', '.join(missing)}",
                       errors=[{"loc": ["fact", k], "msg": "required"} for k in missing])
    for k in ("amount", "count"):
        if k in fact and fact[k] is not None:
            try:
                if float(fact[k]) < 0:
                    raise ValueError
            except (TypeError, ValueError):
                raise ApiError(422, "E_VALIDATION", f"{k} must be a number of zero or more", errors=[{"loc": ["fact", k], "msg": "number"}])
    if fact.get("date"):
        try:
            datetime.fromisoformat(str(fact["date"])[:10])
        except ValueError:
            raise ApiError(422, "E_VALIDATION", "date must be YYYY-MM-DD", errors=[{"loc": ["fact", "date"], "msg": "date"}])
    if valid_from and valid_to and valid_to < valid_from:
        raise ApiError(422, "E_VALIDATION", "valid_to is before valid_from")
    if len(str(fact)) > 5000:
        raise ApiError(413, "E_TOO_LARGE", "The fact is too large")


@router.get("/company/evidence")
def list_evidence(request: Request, kind: str | None = None, q: str | None = None, include_inactive: bool = False,
                  p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        rs = rows(c, """SELECT * FROM company_evidence WHERE (:all OR is_active) AND (CAST(:k AS text) IS NULL OR kind = :k)
                        AND (CAST(:q AS text) IS NULL OR title ILIKE '%' || :q || '%' OR fact::text ILIKE '%' || :q || '%'
                             OR array_to_string(tags, ' ') ILIKE '%' || :q || '%')
                        ORDER BY kind, coalesce(fact->>'period', fact->>'date', '') DESC, title""",
                  all=include_inactive, k=kind, q=(q or "").strip() or None)
    return [evidence_out(r) for r in rs]


def _ref_ok(c, body: EvidenceIn):
    if body.document_version_id:
        try:
            uuid.UUID(body.document_version_id)
        except ValueError:
            raise ApiError(422, "E_VALIDATION", "document_version_id is not a UUID")
        if not one(c, "SELECT 1 FROM document_version WHERE id = :v", v=body.document_version_id):
            raise ApiError(404, "E_NOT_FOUND", "Document version not found")
    if body.product_id and not one(c, "SELECT 1 FROM product WHERE id::text = :p", p=body.product_id):
        raise ApiError(404, "E_NOT_FOUND", "Product not found")


@router.post("/company/evidence", status_code=201)
def create_evidence(body: EvidenceIn, request: Request, p: Principal = Depends(permission("company.manage"))):
    _check(body.kind, body.fact, body.valid_from, body.valid_to)
    with request.app.state.db.org(p.org_id) as c:
        _ref_ok(c, body)
        r = one(c, """INSERT INTO company_evidence (organization_id, kind, title, fact, document_version_id, page, valid_from, valid_to,
                      tags, product_id, created_by) VALUES (:o, :k, :t, CAST(:f AS jsonb), :v, :pg, :vf, :vt, :tg, :pid, :u) RETURNING *""",
                o=p.org_id, k=body.kind, t=body.title.strip(), f=json.dumps(body.fact), v=body.document_version_id, pg=body.page,
                vf=body.valid_from, vt=body.valid_to, tg=[t.strip() for t in body.tags if t.strip()], pid=body.product_id, u=p.user_id)
        out = evidence_out(r)
        record(c, p.org_id, ("user", p.user_id), "company_evidence.create", "company_evidence", r["id"],
               after={k: out[k] for k in ("kind", "title", "fact", "valid_from", "valid_to")}, trace_id=request.state.trace_id)
    return out


class EvidencePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    fact: dict | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    tags: list[str] | None = Field(default=None, max_length=20)
    is_active: bool | None = None
    row_version: int


@router.post("/company/evidence/{evidence_id}")
def update_evidence(evidence_id: str, body: EvidencePatch, request: Request, p: Principal = Depends(permission("company.manage"))):
    try:
        uuid.UUID(evidence_id)
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", "Record not found")
    sent = body.model_dump(exclude_unset=True)
    with request.app.state.db.org(p.org_id) as c:
        r = one(c, "SELECT * FROM company_evidence WHERE id = :i FOR UPDATE", i=evidence_id)
        if not r:
            raise ApiError(404, "E_NOT_FOUND", "Record not found")
        if body.row_version != r["row_version"]:
            raise ApiError(409, "E_STALE_VERSION", "Someone changed this record since you opened it; reload and try again")
        new = {k: r[k] for k in ("title", "fact", "valid_from", "valid_to", "tags", "is_active")}
        for k in new:
            if k in sent and sent[k] is not None or k in ("valid_from", "valid_to") and k in sent:
                new[k] = sent[k]
        _check(r["kind"], new["fact"] or {}, new["valid_from"], new["valid_to"])
        n = one(c, """UPDATE company_evidence SET title = :t, fact = CAST(:f AS jsonb), valid_from = :vf, valid_to = :vt, tags = :tg,
                      is_active = :a, row_version = row_version + 1, updated_by = :u, updated_at = now() WHERE id = :i RETURNING *""",
                t=new["title"], f=json.dumps(new["fact"] or {}), vf=new["valid_from"], vt=new["valid_to"],
                tg=list(new["tags"] or []), a=new["is_active"], u=p.user_id, i=evidence_id)
        before, after = evidence_out(r), evidence_out(n)
        keys = ("title", "fact", "valid_from", "valid_to", "tags", "is_active")
        record(c, p.org_id, ("user", p.user_id), "company_evidence.update", "company_evidence", evidence_id,
               before={k: before[k] for k in keys}, after={k: after[k] for k in keys}, trace_id=request.state.trace_id)
    return after
