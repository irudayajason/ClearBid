"""Evidence library index and retrieval (P5, FR-26, T-208, decision D-012). Deterministic, no model.

When a company, product or OEM document has been parsed, its blocks and table rows are cut into passages of about
900 characters, each with its page and box, and stored with a PostgreSQL full-text vector. Search uses
websearch_to_tsquery; compliance retrieval ORs the requirement's distinctive words and ranks with ts_rank_cd.
Embeddings (pgvector) are a later option for paraphrase recall (E-06, E-07); lexical search is the measured baseline.
"""
import json
import re

from sqlalchemy import text

from .db import one, rows

INDEX_VERSION = "fts-1"
CHUNK_CHARS = 900
LIBRARY_TYPES = ("company_document", "product_document", "oem_confirmation")
STOP = set("""the and for with that this shall must should will have has are was were been being from into onto upon their there
these those which while where when what whom whose such than then they them its our your any all each other able also
only same both more most less least very can could would may might per via under over above below between within without
bidder bidders vendor vendors bank buyer purchaser solution system proposed offered provide provided providing required
requirement requirements support supports supported including include includes etc following given using used use""".split())


def _union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def chunks_from_cdr(cdr: dict) -> list[dict]:
    out = []
    cur = None
    for b in sorted(cdr.get("blocks", []), key=lambda b: (b["page"], b.get("order", 0))):
        t = " ".join(b["text"].split())
        if not t:
            continue
        if cur and cur["page"] == b["page"] and len(cur["text"]) + len(t) < CHUNK_CHARS:
            cur["text"] += " " + t
            cur["boxes"].append(b.get("bbox"))
        else:
            if cur:
                out.append(cur)
            cur = {"page": b["page"], "text": t, "boxes": [b.get("bbox")], "block_id": b.get("block_id"), "table_id": None}
    if cur:
        out.append(cur)
    for t in cdr.get("tables", []):
        rows_ = {}
        for c in t.get("cells", []):
            rows_.setdefault(c["row"], []).append(c)
        for r, cells in sorted(rows_.items()):
            cells.sort(key=lambda c: c["col"])
            txt = " | ".join(" ".join(c["text"].split()) for c in cells if c["text"].strip())
            if len(txt) < 3:
                continue
            page = next((c.get("page") for c in cells if c.get("page")), t["pages"][0])
            out.append({"page": page, "text": txt[:CHUNK_CHARS * 2], "boxes": [c.get("bbox") for c in cells if c.get("page", page) == page],
                        "block_id": None, "table_id": t["table_id"]})
    for c in out:
        c["bbox"] = _union(c.pop("boxes"))
    return out


def index(c, org_id: str, cdr: dict) -> int:
    """Index a parsed library document once per index version. Returns the number of passages written."""
    vid = cdr["document_version_id"]
    if one(c, "SELECT 1 FROM evidence_chunk WHERE document_version_id = :v AND index_version = :i LIMIT 1", v=vid, i=INDEX_VERSION):
        return 0
    n = 0
    for ch in chunks_from_cdr(cdr):
        c.execute(text("""INSERT INTO evidence_chunk (organization_id, document_version_id, page, bbox, block_id, table_id, text, index_version)
                          VALUES (:o, :v, :p, CAST(:b AS jsonb), :bl, :t, :tx, :i)"""),
                  {"o": org_id, "v": vid, "p": ch["page"], "b": json.dumps(ch["bbox"]),
                   "bl": ch["block_id"], "t": ch["table_id"], "tx": ch["text"], "i": INDEX_VERSION})
        n += 1
    return n


def is_library(c, version_id: str) -> bool:
    r = one(c, """SELECT d.tender_id, d.doc_type FROM document_version v JOIN document d ON d.id = v.document_id WHERE v.id = :v""", v=version_id)
    return bool(r) and (r["tender_id"] is None or r["doc_type"] in LIBRARY_TYPES)


def keywords(s: str, limit: int = 10) -> list[str]:
    words, seen = [], set()
    for w in re.findall(r"[a-z][a-z0-9]{2,}", s.lower()):
        if w in STOP or w in seen:
            continue
        seen.add(w)
        words.append(w)
    words.sort(key=len, reverse=True)
    return words[:limit]


def retrieve(c, requirement_text: str, version_ids: list[str], k: int = 4) -> list[dict]:
    words = keywords(requirement_text)
    if not words or not version_ids:
        return []
    q = " | ".join(words)
    return [{"chunk_id": r["id"], "document_version_id": str(r["document_version_id"]), "page": r["page"], "bbox": r["bbox"],
             "block_id": r["block_id"], "table_id": r["table_id"], "text": r["text"], "title": r["filename"], "rank": round(float(r["rank"]), 4)}
            for r in rows(c, """SELECT e.*, v.filename, ts_rank_cd(e.tsv, to_tsquery('english', :q)) AS rank
                                FROM evidence_chunk e JOIN document_version v ON v.id = e.document_version_id
                                WHERE e.document_version_id = ANY(CAST(:v AS uuid[])) AND e.tsv @@ to_tsquery('english', :q)
                                ORDER BY rank DESC, e.id LIMIT :k""", q=q, v=list(version_ids), k=k)]


def search(c, q: str, limit: int = 20) -> list[dict]:
    q = (q or "").strip()
    if not q:
        return []
    return [{"document_version_id": str(r["document_version_id"]), "filename": r["filename"], "doc_type": r["doc_type"],
             "product_id": str(r["product_id"]) if r["product_id"] else None, "page": r["page"], "snippet": r["snippet"],
             "rank": round(float(r["rank"]), 4)}
            for r in rows(c, """SELECT e.document_version_id, e.page, v.filename, d.doc_type, d.product_id,
                                  ts_headline('english', e.text, websearch_to_tsquery('english', :q), 'MaxFragments=2, MaxWords=30, MinWords=12') AS snippet,
                                  ts_rank_cd(e.tsv, websearch_to_tsquery('english', :q)) AS rank
                                FROM evidence_chunk e JOIN document_version v ON v.id = e.document_version_id JOIN document d ON d.id = v.document_id
                                WHERE e.tsv @@ websearch_to_tsquery('english', :q)
                                  AND (d.tender_id IS NULL OR d.doc_type IN ('company_document', 'product_document', 'oem_confirmation'))
                                ORDER BY rank DESC, e.id LIMIT :l""", q=q, l=limit)]
