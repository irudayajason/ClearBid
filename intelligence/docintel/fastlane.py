"""The upload fast lane (D-016): seconds after upload, before the full parse.

Reads the PDF text layer of the first pages only (pdfplumber, no layout model) and returns:
- the document type, from fixed rules on the title page and the file name (the model is asked only when no rule fits);
- tender facts a GeM bid states (bid number, buyer, dates, EMD, value, category), each with its page and the exact
  line it was read from. Dates are parsed by code; nothing here is written by a model.

The full parse (Docling) still runs afterwards and remains the source of requirements, evidence and the checklist.
"""
import re
from pathlib import Path

import pdfplumber

from docintel.gem_fields import GARBAGE

VERSION = "0.1.0"
FIRST_PAGES = 8
SUMMARY_CHARS = 12000

# Order matters: the first rule that fits wins. Each rule is (type, reason, test on title text, test on file name).
TYPE_RULES = [
    ("corrigendum", "names itself a corrigendum or addendum",
     re.compile(r"\b(corrigendum|addendum|amendment\s+no)\b", re.I), re.compile(r"corrig|addend|amend", re.I)),
    ("prebid_reply", "pre-bid queries and replies",
     re.compile(r"\b(pre[- ]?bid\s+(quer|clarif|repl|respons)|replies\s+to\s+(the\s+)?(pre[- ]?bid\s+)?quer|clarifications?\s+to\s+(bidders|pre))", re.I),
     re.compile(r"pre[-_ ]?bid|clarif|quer", re.I)),
    ("bid_document", "GeM bid layout (bid number and bid end date)",
     re.compile(r"Bid\s*Number[^\n]{0,40}GEM/\d{4}/B/\d+", re.I), re.compile(r"GeM[-_ ]?Bid|GEM_\d{4}_B", re.I)),
    ("oem_confirmation", "manufacturer's authorisation",
     re.compile(r"\b(manufacturer'?s?\s+authori[sz]ation|MAF\b|OEM\s+(authori[sz]ation|undertaking|certificate))", re.I),
     re.compile(r"\bMAF\b|OEM", re.I)),
    ("commercial_template", "price or financial bid format",
     re.compile(r"\b(price\s+bid|financial\s+bid|commercial\s+bid|bill\s+of\s+quantit|BOQ\b|price\s+schedule)", re.I),
     re.compile(r"price|boq|financial|commercial", re.I)),
    ("rfp", "request for proposal or tender document",
     re.compile(r"\b(request\s+for\s+(proposal|quotation|bid)|RFP\b|RFQ\b|tender\s+document|notice\s+inviting\s+tender|NIT\b|bid\s+document\s+for)", re.I),
     re.compile(r"\bRFP\b|\bRFQ\b|tender|NIT", re.I)),
    ("annexure", "annexure or appendix",
     re.compile(r"^\s*(annexure|appendix|schedule)\s*[-–:]?\s*[A-Z0-9IVX]+", re.I | re.M), re.compile(r"annex|appendix", re.I)),
]

# GeM bid facts: (field, label shown, regex on one line, value parser). Labels are English after the Hindi is removed.
_DT = r"(\d{2})-(\d{2})-(\d{4})\s+(\d{2}):(\d{2}):(\d{2})"


def _dt(m):
    return f"{m[3]}-{m[2]}-{m[1]}T{m[4]}:{m[5]}:{m[6]}"


FACTS = [
    ("reference", "Bid Number", re.compile(r"Bid\s*Number[^G\n]{0,40}?(GEM/\d{4}/B/\d+)", re.I), None),
    ("submission_at", "Bid End Date/Time", re.compile(r"Bid\s*End\s*Date\s*/?\s*Time.*?" + _DT, re.I), "dt"),
    ("opening_at", "Bid Opening Date/Time", re.compile(r"Bid\s*Opening\s*Date\s*/?\s*Time.*?" + _DT, re.I), "dt"),
    ("buyer", "Organisation Name", re.compile(r"Organi[sz]ation\s*Name\s*:?\s*(.{3,150})$", re.I), None),
    ("item_category", "Item Category", re.compile(r"Item\s*Category\s*:?\s*(.{3,300})$", re.I), None),
    ("contract_period", "Contract Period", re.compile(r"Contract\s*Period\s*:?\s*(.{1,80})$", re.I), None),
    ("emd_amount", "EMD Amount", re.compile(r"EMD\s*Amount[^\d\n]{0,30}?([\d,]{3,})", re.I), None),
    ("estimated_value", "Estimated Bid Value", re.compile(r"Estimated\s*Bid\s*Value[^\d\n]{0,30}?([\d,]{3,})", re.I), None),
    ("quantity", "Total Quantity", re.compile(r"Total\s*Quantity[^\d\n]{0,30}?(\d[\d,]*)", re.I), None),
]


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", GARBAGE.sub(" ", s or "")).strip()


def read_first_pages(pdf: Path, n: int = FIRST_PAGES) -> tuple[dict[int, str], int]:
    with pdfplumber.open(pdf) as d:
        total = len(d.pages)
        texts = {i: d.pages[i - 1].extract_text() or "" for i in range(1, min(n, total) + 1)}
    return texts, total


TITLE_CHARS = 400        # the title zone: the start of page 1, where a document names itself


def detect_type(texts: dict[int, str], filename: str = "") -> tuple[str | None, str | None]:
    """Score every rule instead of taking the first that fits anywhere (4 Dec 2026: an RFP whose page 2 lists the
    pre-bid query date was sorted as pre-bid replies, and the pre-bid replies, which mention amendments, as a
    corrigendum). The title zone counts 3, the file name 2, a mention elsewhere on pages 1 and 2 counts 1.
    On a tie the earlier rule wins (a corrigendum to an RFP is a corrigendum)."""
    head = _clean(texts.get(1, ""))[:TITLE_CHARS]
    body = "\n".join(_clean(texts.get(p, "")) for p in (1, 2))[:4000]
    stem = Path(filename).stem if filename else ""
    best = None
    for t, why, rx, fx in TYPE_RULES:
        score, basis = 0, []
        if rx.search(head):
            score, basis = 3, ["title"]
        elif rx.search(body):
            score, basis = 1, ["first pages"]
        if stem and fx.search(stem):
            score += 2
            basis.append("file name")
        if score and (best is None or score > best[0]):
            best = (score, t, why, basis)
    if not best:
        return None, None
    score, t, why, basis = best
    if score == 1:                       # only a passing mention: too weak to sort a document
        return None, None
    return t, f"{why} ({' and '.join(basis)})"


def facts(texts: dict[int, str]) -> list[dict]:
    """GeM bid facts, each from one line of the text layer. A label printed without a value is skipped."""
    out, seen = [], set()
    for page in sorted(texts):
        for raw in texts[page].splitlines():
            line = _clean(raw)
            if not line:
                continue
            for field, label, rx, kind in FACTS:
                if field in seen:
                    continue
                m = rx.search(line)
                if not m:
                    continue
                if kind == "dt":
                    value, norm = m.group(0)[m.start(1) - m.start(0):].strip(), _dt(m)
                else:
                    value, norm = m.group(1).strip(" :/-"), None
                    if field in ("emd_amount", "estimated_value", "quantity"):
                        norm = value.replace(",", "")
                    if len(value) < 1 or re.fullmatch(r"[\W_]+", value):
                        continue
                seen.add(field)
                out.append({"field": field, "label": label, "value": value[:300], "normalized": norm, "page": page, "quote": line[:500]})
    item = next((f for f in out if f["field"] == "item_category"), None)
    if item and "title" not in seen:            # the item category is the GeM bid's own title
        out.append({**item, "field": "title", "label": "Item Category (as tender title)"})
    return out


def summary_text(texts: dict[int, str]) -> str:
    parts, n = [], 0
    for p in sorted(texts):
        t = _clean(texts[p])
        if not t:
            continue
        parts.append(f"[page {p}] {t}")
        n += len(t)
        if n > SUMMARY_CHARS:
            break
    return "\n".join(parts)[:SUMMARY_CHARS]


DOC_TYPES = ["bid_document", "rfp", "annexure", "prebid_reply", "corrigendum", "commercial_template", "oem_confirmation", "other"]
SUMMARY_SCHEMA = {
    "type": "object", "required": ["summary", "key_points", "doc_type"],
    "properties": {"summary": {"type": "string"}, "key_points": {"type": "array", "items": {"type": "string"}},
                   "doc_type": {"type": "string", "enum": DOC_TYPES}}}
SUMMARY_SYSTEM = """You help a bid team in India sort tender documents as they are uploaded.
You get the text of the first pages of ONE document. Write:
- "summary": 2 or 3 plain sentences: what this document is, who issued it, and what it asks for. No more than 70 words.
- "key_points": up to 5 short points a bid manager should notice first (scope, eligibility, deadlines, money), each under 25 words, taken from the text.
- "doc_type": one of bid_document (GeM bid), rfp, annexure, prebid_reply, corrigendum, commercial_template, oem_confirmation, other.
Use only what the text says. If something is not in the text, leave it out. Do not invent dates, amounts or names."""


def ai_summary(llm, texts: dict[int, str]) -> tuple[dict | None, str | None]:
    """(summary, doc_type guess) from the model, or (None, None) when it gives no usable answer."""
    obj, st = llm.generate_json(SUMMARY_SYSTEM, summary_text(texts), SUMMARY_SCHEMA, {"num_predict": 700})
    if not isinstance(obj, dict) or not str(obj.get("summary") or "").strip():
        return None, None
    pts = [str(p).strip()[:300] for p in (obj.get("key_points") or []) if str(p).strip()][:5]
    guess = obj.get("doc_type") if obj.get("doc_type") in DOC_TYPES else None
    return {"text": str(obj["summary"]).strip()[:1500], "key_points": pts}, guess
