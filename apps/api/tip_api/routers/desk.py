"""D-018 (4 Dec 2026): what makes the desk quicker to use.

DELETE /tenders/{id}                      delete a tender and everything made from it; the person types its title to confirm
GET    /tenders/{id}/trust                how far the results can be trusted: documents read, pages read, quotes checked,
                                          AI double-check, changes, conflicts, people's review; each with the next step
GET    /tenders/{id}/search?q=            words inside the tender's documents, with page and snippet
GET    /tenders/{id}/chat                 questions asked about the tender, with their answers
POST   /tenders/{id}/chat                 ask a question; answered from the documents with checked quotes (labelled AI)
GET    /search?q=                         one search box for everything: tenders, requirements, document text, company files
POST   /company/documents/{id}/category   a person sorts a company document; code never changes it again
GET    /tenders/{id}/library              company documents gathered for this tender
POST   /tenders/{id}/library              gather or release company documents for this tender
"""
import json
import uuid
from datetime import date

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from .. import assistant, sorting
from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, permission
from .core import _tender

router = APIRouter()
READ_LATER = {"queued", "leased", "running"}


def _uuid(v: str, what: str):
    try:
        uuid.UUID(v)
    except (ValueError, TypeError):
        raise ApiError(404, "E_NOT_FOUND", f"{what} not found")


# ---------------------------------------------------------------- delete

class DeleteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm_title: str = Field(min_length=1, max_length=500)


@router.delete("/tenders/{tender_id}")
def delete_tender(tender_id: str, body: DeleteIn, request: Request, p: Principal = Depends(permission("tender.delete"))):
    st = request.app.state
    with st.db.org(p.org_id) as c:
        t = _tender(c, tender_id)
        if " ".join(body.confirm_title.split()).lower() != " ".join((t["title"] or "").split()).lower():
            raise ApiError(422, "E_VALIDATION", "Type the tender's title exactly to confirm", errors=[{"loc": ["confirm_title"], "msg": "does not match"}])
        counts = one(c, """SELECT (SELECT count(*) FROM document WHERE tender_id = :t) AS documents,
                                  (SELECT count(*) FROM requirement WHERE tender_id = :t) AS requirements""", t=tender_id)
        record(c, p.org_id, ("user", p.user_id), "tender.delete", "tender", tender_id,
               before={"title": t["title"], "reference": t["reference"], "state": t["state"], **counts}, trace_id=request.state.trace_id)
        try:
            keys = [r["k"] for r in rows(c, "SELECT k FROM delete_tender(CAST(:t AS uuid)) AS k", t=tender_id)]
        except DBAPIError as e:
            raise ApiError(409, "E_CONFLICT_STATE", "The tender could not be deleted", detail=str(e.orig).split("\n")[0][:200])
    removed = sum(1 for k in keys if st.files.delete(k))
    return {"deleted": True, "tender_id": tender_id, "files_deleted": removed, **counts}


# ---------------------------------------------------------------- trust

def _check(key: str, label: str, state: str, detail: str, action: str | None = None) -> dict:
    return {"key": key, "label": label, "state": state, "detail": detail, "action": action}


@router.get("/tenders/{tender_id}/trust")
def trust(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        docs = rows(c, """SELECT v.id, v.filename, v.mime_type, d.doc_type, d.type_source,
                            (SELECT cd.coverage FROM canonical_document cd WHERE cd.document_version_id = v.id ORDER BY cd.created_at DESC LIMIT 1) AS coverage,
                            (SELECT j.state FROM job j WHERE j.job_type = 'parse_document' AND j.input->'document_version_ids' ? v.id::text
                               ORDER BY j.created_at DESC LIMIT 1) AS parse_state,
                            (SELECT j.id FROM job j WHERE j.job_type = 'parse_document' AND j.input->'document_version_ids' ? v.id::text
                               ORDER BY j.created_at DESC LIMIT 1) AS parse_job,
                            -- AI-checked when the model pass finished on this version, even if it found nothing new
                            -- (a pre-bid reply holds answers, not requirements), or when model-found items exist.
                            (EXISTS (SELECT 1 FROM job j WHERE j.job_type = 'extract_requirements' AND j.state = 'succeeded'
                                     AND j.input->'document_version_ids' ? v.id::text)
                             OR EXISTS (SELECT 1 FROM requirement r WHERE r.document_version_id = v.id AND NOT r.is_superseded
                                        AND r.found_by ? 'model')) AS ai_checked,
                            EXISTS (SELECT 1 FROM job j WHERE j.job_type = 'extract_requirements' AND j.state IN ('queued', 'leased', 'running')
                                    AND j.input->'document_version_ids' ? v.id::text) AS ai_running,
                            (SELECT count(*) FROM requirement r WHERE r.document_version_id = v.id AND NOT r.is_superseded) AS requirements
                          FROM document_version v JOIN document d ON d.id = v.document_id
                          WHERE d.tender_id = :t AND NOT EXISTS (SELECT 1 FROM document_version n WHERE n.supersedes_version_id = v.id)
                          ORDER BY v.uploaded_at""", t=tender_id)
        q = one(c, """SELECT count(*) AS total,
                        count(*) FILTER (WHERE review_status <> 'pending') AS reviewed,
                        count(*) FILTER (WHERE review_status = 'approved') AS approved,
                        count(*) FILTER (WHERE review_status = 'corrected') AS corrected,
                        count(*) FILTER (WHERE review_status = 'rejected') AS rejected,
                        count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM evidence_ref e WHERE e.owner_type = 'requirement' AND e.owner_id = r.id)
                                         AND modality <> 'not_stated') AS no_source,
                        count(*) FILTER (WHERE EXISTS (SELECT 1 FROM evidence_ref e WHERE e.owner_type = 'requirement' AND e.owner_id = r.id
                                                       AND e.verification = 'verbatim')) AS verbatim,
                        count(*) FILTER (WHERE EXISTS (SELECT 1 FROM evidence_ref e WHERE e.owner_type = 'requirement' AND e.owner_id = r.id
                                                       AND e.verification NOT IN ('verbatim', 'normalized'))) AS loose,
                        count(*) FILTER (WHERE disqualifying) AS disqualifying
                      FROM requirement r WHERE r.tender_id = :t AND NOT r.is_superseded""", t=tender_id)
        other = one(c, """SELECT (SELECT count(*) FROM conflict WHERE tender_id = :t AND status = 'open' AND NOT is_superseded) AS conflicts,
                                 (SELECT count(*) FROM amendment WHERE tender_id = :t AND status = 'open' AND NOT is_superseded) AS amendments,
                                 (SELECT count(*) FROM amendment WHERE tender_id = :t AND NOT is_superseded) AS amendments_total,
                                 (SELECT count(*) FROM checklist_item WHERE tender_id = :t AND NOT is_superseded) AS checklist,
                                 (SELECT count(*) FROM checklist_item WHERE tender_id = :t AND NOT is_superseded AND status IN ('done', 'not_applicable')) AS checklist_done""",
                    t=tender_id)
    out_docs, checks = [], []
    for d in docs:
        cov = d["coverage"] or {}
        if cov:
            state = "read"
        elif d["parse_state"] in READ_LATER:
            state = "reading"
        elif d["parse_state"] == "failed":
            state = "failed"
        elif d["mime_type"] != "application/pdf":
            state = "not_pdf"
        else:
            state = "waiting"
        out_docs.append({"document_version_id": str(d["id"]), "filename": d["filename"], "doc_type": d["doc_type"], "type_source": d["type_source"],
                         "state": state, "pages_total": cov.get("pages_total"), "pages_ok": cov.get("pages_ok"),
                         "failed_pages": cov.get("failed_pages") or [], "ai_checked": d["ai_checked"], "requirements": d["requirements"]})
    failed = [d for d in out_docs if d["state"] == "failed"]
    reading = [d for d in out_docs if d["state"] in ("reading", "waiting")]
    if not out_docs:
        checks.append(_check("read", "Documents read", "stop", "No documents yet.", "upload"))
    elif failed:
        checks.append(_check("read", "Documents read", "stop", f"{len(failed)} of {len(out_docs)} could not be read: "
                             + ", ".join(d["filename"] for d in failed) + ". Nothing from them is in the results.", "reread"))
    elif reading:
        checks.append(_check("read", "Documents read", "wait", f"{len(reading)} of {len(out_docs)} still being read.", None))
    else:
        checks.append(_check("read", "Documents read", "ok", f"All {len(out_docs)} documents were read.", None))
    pages = sum(d["pages_total"] or 0 for d in out_docs)
    gaps = sum(len(d["failed_pages"]) for d in out_docs)
    if pages:
        checks.append(_check("pages", "Every page read", "warn" if gaps else "ok",
                             f"{gaps} of {pages} pages could not be read." if gaps else f"All {pages} pages were read.", "reread" if gaps else None))
    pending_types = [d for d in out_docs if d["type_source"] == "pending"]
    checks.append(_check("types", "Document types", "warn" if pending_types else "ok",
                         f"{len(pending_types)} document(s) not sorted yet." if pending_types
                         else "Every document has a type" + (" (some set by rules: check them on the Steps page)." if any(d["type_source"] == "detected" for d in out_docs) else "."),
                         "types" if pending_types else None))
    if q["total"]:
        exact = q["total"] - q["no_source"] - q["loose"]
        checks.append(_check("quotes", "Every item quotes its page", "stop" if q["no_source"] else ("warn" if q["loose"] else "ok"),
                             (f"{q['no_source']} item(s) have no source and must not be relied on. " if q["no_source"] else "")
                             + f"{exact} of {q['total']} quotes match the page text exactly or after spacing is evened out"
                             + (f"; {q['loose']} match only approximately (scanned pages)." if q["loose"] else "."), None))
        read_docs = [d for d in out_docs if d["state"] == "read"]
        ai_docs = [d for d in read_docs if d["ai_checked"]]
        running = [d for d in docs if d["ai_running"]]
        if running:
            checks.append(_check("ai", "AI double-check", "wait", f"Running on {len(running)} document(s). This card updates when it finishes.", None))
        else:
            checks.append(_check("ai", "AI double-check", "ok" if read_docs and len(ai_docs) == len(read_docs) else "warn",
                                 (f"All {len(read_docs)} documents were also read by the AI model." if len(ai_docs) == len(read_docs)
                                  else f"{len(ai_docs)} of {len(read_docs)} documents were also read by the AI model.") if ai_docs
                                 else "Only fixed rules have read the documents. The AI check finds requirements written in other ways.",
                                 "ai" if len(ai_docs) < len(read_docs) else None))
        checks.append(_check("review", "Checked by your team", "ok" if q["reviewed"] == q["total"] else "warn",
                             f"{q['reviewed']} of {q['total']} items reviewed ({q['approved']} approved, {q['corrected']} corrected, "
                             f"{q['rejected']} rejected). Until a person reviews an item it is a candidate.", "review" if q["reviewed"] < q["total"] else None))
    changes = [d for d in out_docs if d["doc_type"] in ("corrigendum", "prebid_reply")]
    if changes:
        unread = [d for d in changes if d["state"] != "read"]
        if unread:
            checks.append(_check("changes", "Corrigenda and pre-bid replies", "stop",
                                 f"{len(unread)} not read yet, so their changes are missing from the results.", "reread"))
        else:
            checks.append(_check("changes", "Corrigenda and pre-bid replies", "warn" if other["amendments"] else "ok",
                                 f"{other['amendments']} of {other['amendments_total']} changes still to acknowledge." if other["amendments"]
                                 else f"{other['amendments_total']} change(s) found and acknowledged.", "changes" if other["amendments"] else None))
    if other["conflicts"]:
        checks.append(_check("conflicts", "Documents agree", "warn", f"{other['conflicts']} place(s) where the documents disagree.", "conflicts"))
    order = {"stop": 0, "warn": 1, "wait": 2, "ok": 3}
    worst = min((c["state"] for c in checks), key=order.get, default="ok")
    score = round(100 * sum(1 for c in checks if c["state"] == "ok") / max(len(checks), 1))
    return {"tender_id": tender_id, "overall": worst, "score": score, "checks": checks, "documents": out_docs,
            "requirements": q, "checklist": {"total": other["checklist"], "done": other["checklist_done"]}}


# ---------------------------------------------------------------- search and questions

@router.get("/tenders/{tender_id}/search")
def tender_search(tender_id: str, request: Request, q: str = "", p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        assistant.ensure_indexed(c, p.org_id, tender_id)
        return {"q": q, "hits": assistant.search(c, tender_id, q)}


def _chat_out(r: dict) -> dict:
    return {"chat_id": str(r["id"]), "question": r["question"], "asked_by": r.get("asked_by"), "created_at": r["created_at"].isoformat(),
            **(r["answer"] or {})}


@router.get("/tenders/{tender_id}/chat")
def chat_history(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        return [_chat_out(r) for r in rows(c, """SELECT ch.*, u.display_name AS asked_by FROM tender_chat ch JOIN app_user u ON u.id = ch.user_id
                                                 WHERE ch.tender_id = :t ORDER BY ch.created_at DESC LIMIT 50""", t=tender_id)][::-1]


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=2, max_length=1000)


@router.post("/tenders/{tender_id}/chat", status_code=201)
def ask(tender_id: str, body: AskIn, request: Request, p: Principal = Depends(permission("tender.view"))):
    st = request.app.state
    question = " ".join(body.question.split())
    talk = assistant.small_talk(question, p.display_name)       # a greeting or "what can you do?": no AI call, no tender facts
    if talk:
        with st.db.org(p.org_id) as c:
            _tender(c, tender_id)
            r = one(c, """INSERT INTO tender_chat (organization_id, tender_id, user_id, question, answer) VALUES (:o, :t, :u, :q, CAST(:a AS jsonb))
                          RETURNING *""", o=p.org_id, t=tender_id, u=p.user_id, q=question, a=json.dumps(talk))
            r["asked_by"] = p.display_name
        return _chat_out(r)
    with st.db.org(p.org_id) as c:
        _tender(c, tender_id)
        assistant.ensure_indexed(c, p.org_id, tender_id)
        ps = assistant.passages(c, tender_id, question)
        history = [{"question": r["question"], "answer": (r["answer"] or {}).get("answer", "")}
                   for r in rows(c, "SELECT question, answer FROM tender_chat WHERE tender_id = :t AND user_id = :u ORDER BY created_at DESC LIMIT 3",
                                 t=tender_id, u=p.user_id)][::-1]
        try:
            cfg = assistant.provider(c, st.secrets)
        except assistant.AskError as e:
            raise ApiError(409, "E_CONFLICT_STATE", str(e))
    try:                                   # outside the transaction: the provider may take several seconds
        answer = assistant.ask(cfg, question, ps, history)
    except assistant.AskError as e:
        raise ApiError(502, "E_AI_UNAVAILABLE", str(e))
    with st.db.org(p.org_id) as c:
        r = one(c, """INSERT INTO tender_chat (organization_id, tender_id, user_id, question, answer) VALUES (:o, :t, :u, :q, CAST(:a AS jsonb))
                      RETURNING *""", o=p.org_id, t=tender_id, u=p.user_id, q=question, a=json.dumps(answer))
        record(c, p.org_id, ("user", p.user_id), "tender.ask", "tender", tender_id,
               after={"chat_id": str(r["id"]), "status": answer["status"], "provider": answer.get("provider"), "passages": len(ps)},
               trace_id=request.state.trace_id)
        r["asked_by"] = one(c, "SELECT display_name FROM app_user WHERE id = :u", u=p.user_id)["display_name"]
    return _chat_out(r)


@router.get("/search")
def search_everything(request: Request, q: str = "", p: Principal = Depends(permission("tender.view"))):
    q = " ".join((q or "").split())[:200]
    if len(q) < 2:
        return {"q": q, "tenders": [], "requirements": [], "passages": [], "company": []}
    like = f"%{q}%"
    with request.app.state.db.org(p.org_id) as c:
        tenders = rows(c, """SELECT id, title, reference, buyer, state FROM tender WHERE purged_at IS NULL
                               AND (title ILIKE :l OR reference ILIKE :l OR buyer ILIKE :l) ORDER BY created_at DESC LIMIT 6""", l=like)
        reqs = rows(c, """SELECT r.id, r.tender_id, r.category, left(r.text, 220) AS text, t.title AS tender_title,
                            (SELECT min(e.page) FROM evidence_ref e WHERE e.owner_type = 'requirement' AND e.owner_id = r.id) AS page
                          FROM requirement r JOIN tender t ON t.id = r.tender_id
                          WHERE NOT r.is_superseded AND t.purged_at IS NULL
                            AND to_tsvector('english', r.text) @@ websearch_to_tsquery('english', :q)
                          ORDER BY ts_rank_cd(to_tsvector('english', r.text), websearch_to_tsquery('english', :q)) DESC LIMIT 8""", q=q)
        passages = rows(c, """SELECT e.document_version_id, e.page, v.filename, d.tender_id, d.doc_type, t.title AS tender_title,
                                ts_headline('english', e.text, websearch_to_tsquery('english', :q), 'StartSel=[[, StopSel=]], MaxFragments=1, MaxWords=24, MinWords=8') AS snippet
                              FROM evidence_chunk e JOIN document_version v ON v.id = e.document_version_id JOIN document d ON d.id = v.document_id
                              LEFT JOIN tender t ON t.id = d.tender_id
                              WHERE e.tsv @@ websearch_to_tsquery('english', :q) AND (t.id IS NULL OR t.purged_at IS NULL)
                              ORDER BY ts_rank_cd(e.tsv, websearch_to_tsquery('english', :q)) DESC LIMIT 8""", q=q)
        company = rows(c, """SELECT v.id, v.filename, d.category, d.folder FROM document_version v JOIN document d ON d.id = v.document_id
                             WHERE d.tender_id IS NULL AND (v.filename ILIKE :l OR d.folder ILIKE :l OR d.category ILIKE :l)
                             ORDER BY v.uploaded_at DESC LIMIT 6""", l=like)
    return {"q": q,
            "tenders": [{"tender_id": str(t["id"]), "title": t["title"], "reference": t["reference"], "buyer": t["buyer"], "state": t["state"]} for t in tenders],
            "requirements": [{"requirement_id": str(r["id"]), "tender_id": str(r["tender_id"]), "tender_title": r["tender_title"],
                              "category": r["category"], "text": r["text"], "page": r["page"]} for r in reqs],
            "passages": [{"document_version_id": str(x["document_version_id"]), "page": x["page"], "filename": x["filename"],
                          "tender_id": str(x["tender_id"]) if x["tender_id"] else None, "tender_title": x["tender_title"],
                          "doc_type": x["doc_type"], "snippet": x["snippet"]} for x in passages],
            "company": [{"document_version_id": str(x["id"]), "filename": x["filename"], "category": x["category"] or "other",
                         "folder": x["folder"]} for x in company]}


# ---------------------------------------------------------------- company documents: categories and tenders

class CategoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: str
    valid_to: date | None = None


@router.post("/company/documents/{version_id}/category")
def set_category(version_id: str, body: CategoryIn, request: Request, p: Principal = Depends(permission("company.manage"))):
    _uuid(version_id, "Document")
    if body.category not in sorting.CATEGORIES:
        raise ApiError(422, "E_VALIDATION", "Unknown category", errors=[{"loc": ["category"], "msg": "not allowed"}])
    with request.app.state.db.org(p.org_id) as c:
        d = one(c, """SELECT d.id, d.category, d.tender_id FROM document_version v JOIN document d ON d.id = v.document_id WHERE v.id = :v""", v=version_id)
        if not d or d["tender_id"]:
            raise ApiError(404, "E_NOT_FOUND", "Company document not found")
        c.execute(text("UPDATE document SET category = :c, category_source = 'user', valid_to = coalesce(:u, valid_to) WHERE id = :d"),
                  {"c": body.category, "u": body.valid_to, "d": d["id"]})
        record(c, p.org_id, ("user", p.user_id), "document.category_set", "document", d["id"],
               before={"category": d["category"]}, after={"category": body.category, "valid_to": body.valid_to}, trace_id=request.state.trace_id)
    return {"document_version_id": version_id, "category": body.category, "category_source": "user"}


@router.get("/tenders/{tender_id}/library")
def tender_library(tender_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        return [{"document_version_id": str(r["vid"]), "document_id": str(r["document_id"]), "filename": r["filename"],
                 "category": r["category"] or "other", "folder": r["folder"], "valid_to": r["valid_to"].isoformat() if r["valid_to"] else None,
                 "linked_at": r["linked_at"].isoformat(), "read_status": r["read_status"]}
                for r in rows(c, """SELECT DISTINCT ON (l.document_id) v.id AS vid, l.document_id, v.filename, d.category, d.folder, d.valid_to, l.linked_at,
                                    CASE WHEN EXISTS (SELECT 1 FROM evidence_chunk e WHERE e.document_version_id = v.id) THEN 'ready'
                                         WHEN j.state IN ('queued','leased','running') THEN 'reading'
                                         WHEN j.state = 'failed' THEN 'failed' ELSE 'not_searchable' END AS read_status
                                    FROM tender_library_link l JOIN document d ON d.id = l.document_id
                                    JOIN document_version v ON v.document_id = d.id
                                    LEFT JOIN LATERAL (SELECT state FROM job WHERE job_type = 'parse_document'
                                        AND input->'document_version_ids' ? v.id::text ORDER BY created_at DESC LIMIT 1) j ON true
                                    WHERE l.tender_id = :t ORDER BY l.document_id, v.version_no DESC""", t=tender_id)]


class LinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_version_ids: list[str] = Field(min_length=1, max_length=500)
    linked: bool = True


@router.post("/tenders/{tender_id}/library")
def link_library(tender_id: str, body: LinkIn, request: Request, p: Principal = Depends(permission("company.manage"))):
    for v in body.document_version_ids:
        _uuid(v, "Document")
    with request.app.state.db.org(p.org_id) as c:
        _tender(c, tender_id)
        docs = rows(c, """SELECT DISTINCT d.id FROM document_version v JOIN document d ON d.id = v.document_id
                          WHERE v.id = ANY(CAST(:v AS uuid[])) AND d.tender_id IS NULL""", v=body.document_version_ids)
        for d in docs:
            if body.linked:
                c.execute(text("""INSERT INTO tender_library_link (tender_id, document_id, organization_id, linked_by) VALUES (:t, :d, :o, :u)
                                  ON CONFLICT DO NOTHING"""), {"t": tender_id, "d": d["id"], "o": p.org_id, "u": p.user_id})
            else:
                c.execute(text("DELETE FROM tender_library_link WHERE tender_id = :t AND document_id = :d"), {"t": tender_id, "d": d["id"]})
        record(c, p.org_id, ("user", p.user_id), "tender.library_" + ("link" if body.linked else "unlink"), "tender", tender_id,
               after={"documents": len(docs)}, trace_id=request.state.trace_id)
    return {"tender_id": tender_id, "changed": len(docs), "linked": body.linked}
