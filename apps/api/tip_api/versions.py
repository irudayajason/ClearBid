"""Document versions and corrigenda (P4-04, FR-22, decision D-010). Deterministic; no model.

- A newer parsed version of a document supersedes the items of its older versions. Rows are flagged, never deleted,
  so the older version stays viewable and the difference can be listed.
- Amendments from a corrigendum are linked to the requirements they touch: similar existing text, the same clause
  number, or the same page. Links are recomputed whenever the tender's requirements or amendments change. Nothing
  is rewritten: a person reads the amendment beside the item.
"""
import re
from difflib import SequenceMatcher

from sqlalchemy import text

from .db import one, rows

TEXT_MATCH = 0.6        # existing text against requirement text
PAGE_TEXT_MATCH = 0.3   # amended text against a requirement on the referenced page
CHANGED = 0.75          # version diff: same item, changed wording
_PUNCT = re.compile(r"[^\w\s.%/-]+")
_HEAD_NO = re.compile(r"(?:^| > )\s*(\d+(?:\.\d+){0,5})\b")


def norm(s: str | None) -> str:
    return " ".join(_PUNCT.sub(" ", (s or "").lower()).split())


def similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if len(a) >= 30 and (a[:60] in b or b[:60] in a):
        return 0.9
    m = SequenceMatcher(None, a, b, autojunk=False)
    if m.real_quick_ratio() < 0.3 or m.quick_ratio() < 0.3:
        return 0.0
    return m.ratio()


def settle_versions(c, tender_id: str) -> int:
    """For each document, the latest parsed version's items are current; items of every other version are superseded."""
    latest = rows(c, """SELECT DISTINCT ON (v.document_id) v.document_id, v.id AS version_id
                        FROM document_version v JOIN document d ON d.id = v.document_id
                        WHERE d.tender_id = :t AND EXISTS (SELECT 1 FROM canonical_document cd WHERE cd.document_version_id = v.id)
                        ORDER BY v.document_id, v.version_no DESC""", t=tender_id)
    n = 0
    for l in latest:
        older = [str(r["id"]) for r in rows(c, "SELECT id FROM document_version WHERE document_id = :d AND id <> :v",
                                            d=l["document_id"], v=l["version_id"])]
        if not older:
            continue
        n += c.execute(text("""UPDATE requirement SET is_superseded = true, superseded_by_version = :v
                               WHERE tender_id = :t AND NOT is_superseded AND document_version_id = ANY(CAST(:o AS uuid[]))"""),
                       {"v": l["version_id"], "t": tender_id, "o": older}).rowcount
        c.execute(text("""UPDATE checklist_item SET is_superseded = true, superseded_by_version = :v
                          WHERE tender_id = :t AND NOT is_superseded AND document_version_id = ANY(CAST(:o AS uuid[]))"""),
                  {"v": l["version_id"], "t": tender_id, "o": older})
        c.execute(text("""UPDATE amendment SET is_superseded = true
                          WHERE tender_id = :t AND NOT is_superseded AND document_version_id = ANY(CAST(:o AS uuid[]))"""),
                  {"t": tender_id, "o": older})
    return n


def _requirements(c, tender_id: str) -> list[dict]:
    return rows(c, """SELECT r.id, r.text, r.subcategory, d.doc_type,
                        (SELECT min(e.page) FROM evidence_ref e WHERE e.owner_type = 'requirement' AND e.owner_id = r.id) AS page
                      FROM requirement r LEFT JOIN document_version v ON v.id = r.document_version_id
                      LEFT JOIN document d ON d.id = v.document_id
                      WHERE r.tender_id = :t AND NOT r.is_superseded""", t=tender_id)


def match(amendment: dict, reqs: list[dict]) -> list[tuple[str, str, float]]:
    """(requirement id, basis, score) for every requirement the amendment touches. Corrigendum items are skipped."""
    a = amendment
    existing, amended = norm(a.get("existing_text")), norm(a.get("amended_text"))
    clause = (a.get("refers_to") or {}).get("clause")
    clause = clause if clause and re.fullmatch(r"\d+(?:\.\d+){0,5}", clause) else None
    page = (a.get("refers_to") or {}).get("page")
    out = []
    for r in reqs:
        if r["doc_type"] == "corrigendum":
            continue
        rt = norm(r["text"])
        if len(existing) >= 20:
            s = similarity(existing, rt)
            if s >= TEXT_MATCH:
                out.append((str(r["id"]), "text", round(min(s, 1.0), 3)))
                continue
        if clause:
            heads = _HEAD_NO.findall(r["subcategory"] or "")
            if any(h == clause or h.startswith(clause + ".") for h in heads) or re.match(re.escape(clause) + r"\b", rt):
                out.append((str(r["id"]), "clause", 0.7))
                continue
        if page and r["page"] == page and r["doc_type"] in ("rfp", "annexure", None):
            s = similarity(amended, rt)
            out.append((str(r["id"]), "page_text", 0.6) if s >= PAGE_TEXT_MATCH else (str(r["id"]), "page", 0.3))
    return out


def relink(c, tender_id: str, org_id: str) -> int:
    ams = rows(c, "SELECT id, payload FROM amendment WHERE tender_id = :t AND NOT is_superseded", t=tender_id)
    c.execute(text("DELETE FROM amendment_link WHERE amendment_id IN (SELECT id FROM amendment WHERE tender_id = :t)"), {"t": tender_id})
    if not ams:
        return 0
    reqs = _requirements(c, tender_id)
    n = 0
    for a in ams:
        for rid, basis, score in match(a["payload"], reqs):
            c.execute(text("""INSERT INTO amendment_link (amendment_id, requirement_id, organization_id, basis, score)
                              VALUES (:a, :r, :o, :b, :s) ON CONFLICT DO NOTHING"""),
                      {"a": a["id"], "r": rid, "o": org_id, "b": basis, "s": score})
            n += 1
    return n


def _latest_run_items(c, version_id: str) -> list[dict]:
    run = one(c, """SELECT run_id FROM requirement WHERE document_version_id = :v GROUP BY run_id
                    ORDER BY max(created_at) DESC LIMIT 1""", v=version_id)
    if not run:
        return []
    return rows(c, """SELECT r.id, r.text, r.attribute, r.review_status,
                        (SELECT min(e.page) FROM evidence_ref e WHERE e.owner_type = 'requirement' AND e.owner_id = r.id) AS page
                      FROM requirement r WHERE r.document_version_id = :v AND r.run_id = :r ORDER BY r.order_key NULLS LAST""",
                v=version_id, r=run["run_id"])


def diff(c, old_version: str, new_version: str) -> dict:
    """Requirements removed, added and changed between two versions of a document (latest run of each)."""
    old, new = _latest_run_items(c, old_version), _latest_run_items(c, new_version)
    by_text = {}
    for o in old:
        by_text.setdefault(norm(o["text"]), []).append(o)
    unmatched_new, used = [], set()
    unchanged = 0
    for n in new:
        hit = next((o for o in by_text.get(norm(n["text"]), []) if o["id"] not in used), None)
        if hit:
            used.add(hit["id"])
            unchanged += 1
        else:
            unmatched_new.append(n)
    rest_old = [o for o in old if o["id"] not in used]
    changed, added = [], []
    for n in unmatched_new:
        nt = norm(n["text"])
        best, score = None, 0.0
        for o in rest_old:
            if o["id"] in used:
                continue
            s = similarity(norm(o["text"]), nt)
            if s > score:
                best, score = o, s
        if best and score >= CHANGED:
            used.add(best["id"])
            changed.append({"before": _brief(best), "after": _brief(n), "similarity": round(score, 3)})
        else:
            added.append(_brief(n))
    removed = [_brief(o) for o in rest_old if o["id"] not in used]
    return {"old_version_id": str(old_version), "new_version_id": str(new_version), "unchanged": unchanged,
            "changed": changed[:500], "added": added[:500], "removed": removed[:500],
            "counts": {"changed": len(changed), "added": len(added), "removed": len(removed)}}


def _brief(r: dict) -> dict:
    return {"requirement_id": str(r["id"]), "text": r["text"][:600], "page": r["page"], "review_status": r["review_status"]}
