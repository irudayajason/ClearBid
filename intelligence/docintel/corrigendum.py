"""Amendments in a corrigendum or addendum (P4-04, FR-22, decision D-010). Deterministic, no model.

Indian tender corrigenda follow two layouts, often both in one document:
1. A table with a column for the existing text and one for the amended text, usually with page and clause columns
   ("S. No. | RFP Page No. | Clause | Existing Clause | Amended Clause").
2. Sentences such as "Clause 4.1 shall be read as ..." or "The last date of bid submission is extended to 15.03.2024".

Every amendment carries the amended text as its quote, checked against the page text layer. The hub links each
amendment to the requirements it touches (same clause, same page, or similar existing text); nothing here changes a
requirement, and no amendment is applied automatically. A person reads the amendment beside the item it affects.
"""
import re
import uuid

from aiengine.validate import check_quote

VERSION = "0.1.0"
TITLE = re.compile(r"\b(corrigendum|addendum|amendment)\b", re.I)
EXISTING = re.compile(r"\b(existing|original|old|as\s+per\s+(the\s+)?(rfp|tender|bid)|earlier|present)\b", re.I)
AMENDED = re.compile(r"\b(amended|revised|modified|new|changed|read\s+as|now\s+read|clarification|amendment)\b", re.I)
PAGE_HEAD = re.compile(r"\bpage\b|\bpg\.?\b", re.I)
CLAUSE_HEAD = re.compile(r"\b(clause|section|para(graph)?|annexure|point)\b", re.I)
SERIAL_HEAD = re.compile(r"^\s*(s\.?\s*no\.?|sr\.?\s*no\.?|sl\.?\s*no\.?|#|no\.?)\s*$", re.I)
CLAUSE_NO = re.compile(r"\b(\d+(?:\.\d+){0,5})\b")
PAGE_NO = re.compile(r"\d{1,4}")
READ_AS = re.compile(r"(?P<ref>(?:clause|section|para(?:graph)?)\s*(?:no\.?\s*)?(?P<clause>\d+(?:\.\d+){0,5})[^.]{0,120}?)"
                     r"(?:shall|should|may|will|is to|are to)\s+(?:now\s+)?be\s+read\s+as\s*[:\-]?\s*(?P<new>.+)", re.I | re.S)
EXTENDED = re.compile(r"(?P<what>(?:last|due|closing|end)\s+date[^.]{0,80}?|bid\s+(?:submission|end|opening)[^.]{0,60}?)"
                      r"(?:has\s+been\s+|is\s+(?:hereby\s+)?|stands\s+)?(?:extended|revised|changed|postponed|preponed)\s+(?:up\s*)?to\s*:?\s*"
                      r"(?P<date>\d{1,2}[./-]\d{1,2}[./-]\d{2,4})(?:\s*(?:at|upto|up\s+to|till|by)?\s*(?P<time>\d{1,2}[:.]\d{2})\s*(?P<ampm>[ap]\.?m\.?|hrs|hours)?)?",
                      re.I)


def is_corrigendum(cdr: dict) -> bool:
    """A corrigendum names itself near the start, or has an existing/amended table."""
    first = " ".join(b["text"] for b in cdr["blocks"] if b["page"] <= 2)[:3000]
    return bool(TITLE.search(first)) or any(_columns(t) for t in cdr["tables"])


def _rows(t: dict) -> dict[int, dict[int, dict]]:
    out: dict[int, dict[int, dict]] = {}
    for c in t["cells"]:
        out.setdefault(c["row"], {})[c["col"]] = c
    return out


def _columns(t: dict) -> dict | None:
    """Column roles from the header row, or None when the table is not an existing/amended table."""
    rows = _rows(t)
    if not rows:
        return None
    head_row = min(rows)
    head = {k: " ".join(c["text"].split()) for k, c in rows[head_row].items()}
    old = next((k for k, h in head.items() if EXISTING.search(h)), None)
    new = next((k for k, h in sorted(head.items(), reverse=True) if AMENDED.search(h) and k != old), None)
    if new is None or (old is None and not any(CLAUSE_HEAD.search(h) for h in head.values())):
        return None
    page = next((k for k, h in head.items() if PAGE_HEAD.search(h) and k not in (old, new)), None)
    clause = next((k for k, h in head.items() if CLAUSE_HEAD.search(h) and k not in (old, new, page)), None)
    serial = next((k for k, h in head.items() if SERIAL_HEAD.match(h) and k not in (old, new, page, clause)), None)
    return {"head": head_row, "old": old, "new": new, "page": page, "clause": clause, "serial": serial}


def _date(d: str, tm: str | None, ampm: str | None) -> str | None:
    p = re.split(r"[./-]", d)
    day, month, year = int(p[0]), int(p[1]), int(p[2])
    year += 2000 if year < 100 else 0
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return None
    out = f"{year:04d}-{month:02d}-{day:02d}"
    if tm:
        h, m = (int(x) for x in re.split(r"[:.]", tm))
        if ampm and ampm.lower().startswith("p") and h < 12:
            h += 12
        if ampm and ampm.lower().startswith("a") and h == 12:
            h = 0
        if 0 <= h < 24 and 0 <= m < 60:
            out += f"T{h:02d}:{m:02d}:00"
    return out


def extract(cdr: dict, page_text: dict[int, str], tender_id: str, run_id: str | None = None) -> tuple[list[dict], dict]:
    """amendment items for every row of an existing/amended table and every "read as" or date-extension sentence."""
    run_id = run_id or str(uuid.uuid4())
    vid = cdr["document_version_id"]
    scores = {p["page"]: p["quality"]["score"] for p in cdr["pages"]}
    items, stats = [], {"tables": 0, "table_rows": 0, "sentences": 0, "date_changes": 0, "dropped_unverified": 0}
    seen = set()

    def add(kind, page, bbox, amended, existing=None, clause=None, ref_page=None, serial=None, normalized=None,
            block_id=None, table_id=None, row=None):
        amended = " ".join(amended.split())
        if len(amended) < 3:
            return
        key = (kind, clause, ref_page, amended[:200])
        if key in seen:
            return
        ver = check_quote(amended, page_text.get(page, ""))
        if ver == "unverified":
            stats["dropped_unverified"] += 1
            return
        seen.add(key)
        conf = round(0.9 * scores.get(page, 1.0) if ver == "verbatim" else 0.8 * scores.get(page, 1.0), 3)
        items.append({"amendment_id": str(uuid.uuid4()), "tender_id": tender_id, "document_version_id": vid,
                      "serial": serial, "kind": kind,
                      "refers_to": {"page": ref_page, "clause": clause},
                      "existing_text": " ".join(existing.split())[:4000] if existing else None,
                      "amended_text": amended[:4000], "normalized": normalized,
                      "sources": [{"document_version_id": vid, "page": page, "bbox": bbox, "block_id": block_id,
                                   "table_id": table_id, "row": row, "quote": amended[:2000], "verification": ver, "source_url": None}],
                      "confidence": conf, "run_id": run_id})

    for t in cdr["tables"]:
        cols = _columns(t)
        if not cols:
            continue
        stats["tables"] += 1
        for r, cells in sorted(_rows(t).items()):
            if r == cols["head"] or cols["new"] not in cells or not cells[cols["new"]]["text"].strip():
                continue
            new = cells[cols["new"]]
            get = lambda k: cells[cols[k]]["text"].strip() if cols[k] is not None and cols[k] in cells else None   # noqa: E731
            clause_txt, page_txt = get("clause"), get("page")
            # "4.2 (b)" or "Clause 4.2" is a clause number; "Annexure 9" stays a name, never clause 9
            m = CLAUSE_NO.search(clause_txt or "") if re.match(r"\s*(?:(?:clause|section|para(?:graph)?)\s*(?:no\.?)?\s*)?\d", clause_txt or "", re.I) else None
            p = PAGE_NO.search(page_txt or "")
            stats["table_rows"] += 1
            add("clause_change", new.get("page") or t["pages"][0], new.get("bbox"), new["text"], existing=get("old"),
                clause=m.group(1) if m else (clause_txt[:80] if clause_txt else None),
                ref_page=int(p.group(0)) if p else None, serial=get("serial"), table_id=t["table_id"], row=r)

    for b in cdr["blocks"]:
        text = " ".join(b["text"].split())
        for m in READ_AS.finditer(text):
            stats["sentences"] += 1
            new = re.split(r"(?<=[.;])\s+(?=(?:clause|section|para)\b)", m.group("new"), flags=re.I)[0]
            add("clause_change", b["page"], b.get("bbox"), new, clause=m.group("clause"), block_id=b["block_id"])
        for m in EXTENDED.finditer(text):
            when = _date(m.group("date"), m.group("time"), m.group("ampm"))
            if not when:
                continue
            stats["date_changes"] += 1
            what = " ".join(m.group("what").split()).lower()
            field = "opening_at" if "opening" in what else "submission_at"
            add("date_change", b["page"], b.get("bbox"), m.group(0), clause=None, block_id=b["block_id"],
                normalized={"operator": "eq", "value": when, "unit": "IST", "field": field})
    items.sort(key=lambda i: (i["sources"][0]["page"], i["sources"][0].get("row") or 0))
    return items, stats
