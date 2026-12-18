"""GeM bid metadata from a parsed CDR (P3-02; T-108, FR-04; fixes KI-06).

Deterministic, no LLM. GeM bid documents print most fields as a two-column label/value table (labels are bilingual:
garbled Hindi, then "/", then English). Docling keeps that table, so a value is paired with its label by position,
not by a flat regex over text. A few fields sit in text blocks ("Bid Number: ...", "EMD Amount ...").

Every value is quoted and the quote is checked against the PDF's own text layer (not the CDR it came from).
A field the document does not state becomes a `not_stated` item; nothing is guessed.
"""
import re
import uuid
from dataclasses import dataclass
from typing import Callable

from aiengine.validate import check_numbers, check_quote, confidence

VALUE_ONLY_FACTOR = 0.85     # a quote without its label is weaker evidence; the box still marks the row
GARBAGE = re.compile(r"\(cid:\d+\)|[ऀ-ॿ-�]")


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", GARBAGE.sub(" ", s)).strip()


def english_label(s: str) -> str:
    """'<garbled Hindi> /Bid End Date/Time' -> 'Bid End Date/Time'."""
    c = clean(s)
    if re.match(r"[A-Za-z]", c):        # OCR (D-009): the English label comes first and the Hindi is junk after it
        return c.strip(" /")
    m = re.search(r"/\s*([A-Za-z].*)$", c)
    return (m.group(1) if m else c).strip(" /")


# value parsers return (normalized, display) or None if the text is not a valid value
def _datetime(v):
    m = re.search(r"(\d{2})-(\d{2})-(\d{4})\s+(\d{2}):(\d{2}):(\d{2})", v)
    return ({"operator": "eq", "value": f"{m[3]}-{m[2]}-{m[1]}T{m[4]}:{m[5]}:{m[6]}", "unit": "IST"}, m[0]) if m else None


def _date(v):
    m = re.search(r"(\d{2})-(\d{2})-(\d{4})", v)
    return ({"operator": "eq", "value": f"{m[3]}-{m[2]}-{m[1]}", "unit": "IST"}, m[0]) if m else None


def _number(unit, pattern=r"([\d,]+(?:\.\d+)?)", op="eq"):
    def parse(v):
        m = re.search(pattern, v)
        if not m:
            return None
        n = m.group(1).replace(",", "")
        return {"operator": op, "value": float(n) if "." in n else int(n), "unit": unit}, m.group(0)
    return parse


def _text(v):
    v = clean(v)
    return ({"operator": "text", "value": v, "unit": None}, v) if v else None


def _yes_no(v):
    m = re.match(r"\s*(Yes|No)\b", clean(v), re.I)
    return ({"operator": "eq", "value": m.group(1).capitalize(), "unit": None}, m.group(1)) if m else None


@dataclass(frozen=True)
class Field:
    key: str
    title: str
    label: str                      # regex on the English label (table rows)
    parse: Callable
    category: str = "metadata"
    modality: str = "informational"
    critical: bool = False          # money and dates always need a human (Document 05 B5)
    inline: str | None = None       # regex on block text: label followed by value (group 1)


FIELDS = [
    Field("bid_number", "Bid number", r"^Bid Number", _text, inline=r"Bid\s*Number[^G\n]{0,20}?(GEM/\d{4}/B/\d+)"),
    # OCR (D-009) leaves junk from the Hindi label, and a full-width colon, between the label and the value.
    Field("dated", "Bid dated", r"^Dated", _date, critical=True, inline=r"Dated[^\d\n]{0,12}?(\d{2}-\d{2}-\d{4})"),
    Field("bid_end", "Bid end date/time", r"^Bid End Date", _datetime, critical=True),
    Field("bid_opening", "Bid opening date/time", r"^Bid Opening Date", _datetime, critical=True),
    Field("offer_validity_days", "Bid offer validity", r"^Bid Offer Validity", _number("days", r"(\d+)\s*\(?\s*Days"), critical=True),
    Field("ministry", "Ministry / State", r"^Ministry", _text),
    Field("department", "Department", r"^Department Name", _text),
    Field("organisation", "Organisation", r"^Organisation Name", _text),
    Field("office", "Office", r"^Office Name", _text),
    Field("item_category", "Item category", r"^Item Category", _text),
    Field("contract_period", "Contract period", r"^Contract Period", _text),
    Field("min_avg_turnover", "Minimum average annual turnover (3 years)", r"^Minimum Average Annual Turnover",
          _number("INR lakh", r"([\d,]+(?:\.\d+)?)\s*Lakh", op="gte"), category="eligibility", modality="mandatory", critical=True),
    Field("past_experience_years", "Years of past experience required", r"^Years of Past Experience",
          _number("years", r"(\d+)\s*Year", op="gte"), category="eligibility", modality="mandatory", critical=True),
    Field("mse_relaxation", "MSE relaxation for experience and turnover", r"^MSE Relaxation", _yes_no, category="eligibility"),
    Field("startup_relaxation", "Startup relaxation for experience and turnover", r"^Startup Relaxation", _yes_no, category="eligibility"),
    Field("emd_amount", "EMD amount", r"^EMD Amount", _number("INR"), category="emd", modality="mandatory", critical=True,
          inline=r"EMD\s*Amount\s*:?\s*([\d,]+)"),
    Field("epbg_percent", "ePBG percentage", r"^ePBG Percentage", _number("%", r"(\d+(?:\.\d+)?)"), category="commercial",
          modality="mandatory", critical=True, inline=r"ePBG\s*Percentage\s*\(%\)\s*:?\s*(\d+(?:\.\d+)?)"),
    Field("estimated_value", "Estimated bid value", r"^Estimated Bid Value", _number("INR"), critical=True,
          inline=r"Estimated\s*Bid\s*Value\s*:?\s*([\d,]+)"),
]


def is_gem_bid(cdr: dict) -> bool:
    text = " ".join(clean(b["text"]) for b in cdr["blocks"] if b["page"] <= 2)
    # OCR pages (D-009) can put junk between the label and the number, or the number in its own block.
    return bool(re.search(r"Bid\s*Number\s*:?\s*GEM/\d{4}/B/\d+", text)
                or (re.search(r"Bid\s*Number", text) and re.search(r"\bGEM/\d{4}/B/\d+", text) and re.search(r"Government\s*e\s*-?\s*Marketplace|\bGeM\b", text)))


def _union(a, b):
    if not a:
        return b
    if not b:
        return a
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def _candidates(cdr: dict):
    """Yield (english label, value text, page, bbox, table_id, row, block_id) for every label/value pair."""
    for t in cdr["tables"]:
        rows = {}
        for c in t["cells"]:
            rows.setdefault(c["row"], {})[c["col"]] = c
        for r, cells in rows.items():
            if 0 in cells and 1 in cells and cells[1]["text"].strip():
                lab, val = cells[0], cells[1]
                box = _union(lab.get("bbox"), val.get("bbox")) if lab.get("page") == val.get("page") else val.get("bbox")
                yield english_label(lab["text"]), clean(val["text"]), val.get("page") or t["pages"][0], box, t["table_id"], r, None


def _quote(label: str, value_text: str, page_text: str) -> tuple[str, str]:
    """Prefer 'label value' as it appears in the text layer; fall back to the value alone."""
    for q in (f"{label} {value_text}", f"{label}: {value_text}", value_text):
        v = check_quote(q, page_text)
        if v != "unverified":
            return q, v
    return value_text, "unverified"


def extract(cdr: dict, page_text: dict[int, str], tender_id: str, run_id: str | None = None) -> list[dict]:
    """extracted-requirement items for every field in FIELDS (found, or not_stated)."""
    run_id = run_id or str(uuid.uuid4())
    vid = cdr["document_version_id"]
    scores = {p["page"]: p["quality"]["score"] for p in cdr["pages"]}
    ocr_read = any(p.get("text_source") == "ocr" for p in cdr["pages"])
    found = {}
    for label, value, page, box, table_id, row, block_id in _candidates(cdr):
        for f in FIELDS:
            if f.key not in found and re.search(f.label, label, re.I) and (parsed := f.parse(value)):
                found[f.key] = ((parsed[0], value), page, box, table_id, row, block_id, label)   # show the whole cell
    for b in cdr["blocks"]:
        text = clean(b["text"])
        for f in FIELDS:
            if f.key in found or not f.inline:
                continue
            m = re.search(f.inline, text, re.I)
            if m and (parsed := f.parse(m.group(1))):
                found[f.key] = (parsed, b["page"], b["bbox"], None, None, b["block_id"], None, m.group(0))
    items = []
    for i, f in enumerate(FIELDS):
        base = {"requirement_id": str(uuid.uuid4()), "tender_id": tender_id, "category": f.category, "subcategory": "gem_bid",
                "attribute": f"gem.{f.key}", "disqualifying": False, "marks": None, "proof_required": [],
                "response_scheme": None, "order_key": f"gem.{i:03d}", "review_status": "pending", "run_id": run_id}
        if f.key not in found:
            if ocr_read:      # D-009: OCR can lose a cell, so "not found" is not proof the document is silent
                items.append({**base, "text": f"{f.title}: not found. The document was read by OCR, so check the page",
                              "normalized": None, "modality": "not_stated", "sources": [], "confidence": 0.5, "needs_review": True})
                continue
            items.append({**base, "text": f"{f.title}: not stated in the document", "normalized": None, "modality": "not_stated",
                          "sources": [], "confidence": 1.0, "needs_review": f.critical})
            continue
        (norm, display), page, box, table_id, row, block_id, label, *inline = found[f.key]
        if inline:                                   # block match: the matched span is the quote candidate
            q, ver = (inline[0], check_quote(inline[0], page_text.get(page, "")))
            if ver == "unverified":
                q, ver = _quote("", display, page_text.get(page, ""))
        else:
            q, ver = _quote(label, display, page_text.get(page, ""))
        numbers_ok = check_numbers([norm.get("value")] if norm["operator"] != "text" else [], q)
        conf = confidence(ver, scores.get(page, 1.0), True if numbers_ok else False)
        value_only = q == display and not inline     # label not found next to the value in the text layer
        if value_only:
            conf = round(conf * VALUE_ONLY_FACTOR, 3)
        items.append({**base, "text": f"{f.title}: {display}", "normalized": norm, "modality": f.modality,
                      "sources": [{"document_version_id": vid, "page": page, "bbox": box, "block_id": block_id,
                                   "table_id": table_id, "row": row, "quote": q, "verification": ver, "source_url": None}],
                      "confidence": conf, "needs_review": f.critical or ver == "unverified" or not numbers_ok or conf < 0.8})
    return items
