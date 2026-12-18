"""Rule-based requirement candidates from any parsed document (first P4 step; ADR-010 exhaustive, every block read).

No LLM. Two sources, both read in full:
1. Obligation sentences: "shall", "must", "mandatory", "is required", "required to", "will be required", "has to",
   "is to be", "should", "desirable", "preferred". Modality comes from the words (Document 05: never guess
   mandatory): must/shall/mandatory/required -> mandatory; should/desirable/preferred -> preferred.
2. Numbered compliance tables (a serial number in the first column, five or more rows, e.g. RFP Table A): each row
   is one item, modality "unknown" unless its own words say otherwise.

Category comes from the section path (headings), then the sentence itself. Every quote is checked against the
PDF text layer: first the whole page, then (for table cells, whose lines interleave with neighbouring columns in the
page text) only the text inside the item's own box. An item whose quote does not verify either way is dropped and
counted, never shown as evidence.
These are candidates for review, not reviewed requirements: every item needs_review.

0.3.0 (P4-03, D-007): running headers and footers are skipped; a list item or numbered table row under a lead-in that
ends with ":" carries that lead-in (text = lead-in + item, two verified sources, modality from the item's words then the
lead-in's); list items with no obligation word of their own are taken when their lead-in has one; a lead-in that
introduces such items is not listed again on its own; the buyer's own terms are kept as "informational".
"""
import re
import uuid
from typing import Callable

from aiengine import pack
from aiengine.validate import check_quote, confidence
from docintel import context

VERSION = "0.3.0"

MANDATORY = re.compile(r"\b(shall|must|mandatory|mandatorily|is required|are required|required to|will be required|has to|have to|"
                       r"is to be|are to be|compulsory|obligatory|at least|minimum of|not less than)\b", re.I)
PREFERRED = re.compile(r"\b(should|desirable|preferred|preferably|may be considered)\b", re.I)
NEGATIVE_ONLY = re.compile(r"^(the bank|bank|buyer|the buyer|purchaser)\s+(shall|may|will)\s+(not\s+)?(be\s+)?(liable|responsible|entitled)", re.I)
# Never split after an abbreviation: "turnover of Rs. 50 crore", "Sr. No. 4", "i.e. the bidder" (found by the P4-01 tests).
ABBREV = ("Rs", "No", "Nos", "Sr", "Cl", "Mr", "Ms", "Dr", "viz", "vs", "Rupees", "approx", "Govt", "Pvt", "Ltd", "Co", "Annex", "Para", "Sec")
SENTENCE = re.compile("".join(rf"(?<!\b{a}\.)" for a in ABBREV) + r"(?<!\bi\.e\.)(?<!\be\.g\.)(?<=[.;:?])\s+(?=[A-Z0-9(\"'])")
MIN_CHARS, MAX_CHARS = 25, 900
# "May reject the bid" only when the text itself says so (KI-27): the model marked 343 RFP items, 21 had such words.
REJECTION = re.compile(r"reject|disqualif|not be (considered|evaluated|eligible|accepted)|ineligib|summarily|"
                       r"liable to be (rejected|disqualified)|non-?responsive", re.I)
# A numbered table whose header names a question-and-answer exchange (pre-bid queries and the Bank's replies, or the
# blank query form in an RFP annexure) holds bidders' questions, not the buyer's requirements. Pre-bid handling is SF-02.
QA_HEADER = re.compile(r"\b(clarification|quer(y|ies)|bank'?s? response|buyer'?s? response)", re.I)

# First match wins; checked against the deepest heading first, then its parents, then the sentence.
# "Annexure" is deliberately absent: it says where text is, not what it is about.
CATEGORIES = [
    ("emd", r"\b(emd|earnest money|bid security|bid securing)\b"),
    ("eligibility", r"\b(eligib|pre-?qualif|qualification criteri|turnover|net worth|experience criteri)"),
    ("scoring", r"\b(evaluation|scoring|marks|weightage|qcbs|technical score)\b"),
    ("commercial", r"\b(payment|price|commercial|invoice|retention|milestone|cost|charges|tax)"),
    ("legal", r"\b(penalt|liquidated|terminat|indemn|liabilit|arbitrat|jurisdiction|integrity pact|confidential|non-disclosure|force majeure|dispute)"),
    ("submission", r"\b(submission|submit|bid form|format|e-?tender|bid document|signed|seal)"),
    ("technical", r"\b(technical|functional|specification|integration|solution|module|platform|architecture|security|compliance criteria)"),
    ("scope", r"\b(scope|deliver|implementation|services?|support|training|warranty|sla|service level|uptime)"),
]
CATEGORY_RE = [(c, re.compile(p, re.I)) for c, p in CATEGORIES]


def categorize(section_path: list[str], text: str) -> str:
    """The deepest heading that names a category wins; then its parents; then the sentence itself."""
    for source in [*reversed(section_path), text]:
        for cat, rx in CATEGORY_RE:
            if source and rx.search(source):
                return cat
    return "other"


def modality(text: str) -> str:
    if MANDATORY.search(text):
        return "mandatory"
    if PREFERRED.search(text):
        return "preferred"
    return "unknown"


def item_modality(item: str, lead: str | None = None) -> str:
    """D-007: the buyer's own terms are informational; otherwise the item's words, then its lead-in's words, decide."""
    whole = context.with_lead(lead, item) if lead else item
    if context.buyer_term(whole):
        return "informational"
    m = modality(item)
    if m == "unknown" and lead:
        m = modality(lead)
    return m


def _sentences(text: str):
    flat = re.sub(r"\s+", " ", text).strip()
    for s in SENTENCE.split(flat):
        s = s.strip()
        if MIN_CHARS <= len(s) <= MAX_CHARS:
            yield s


def _serial_tables(cdr: dict, stats: dict):
    """Tables whose first column carries a serial number on five or more rows, except question-and-answer tables."""
    for t in cdr["tables"]:
        rows = {}
        for c in t["cells"]:
            rows.setdefault(c["row"], {})[c["col"]] = c
        numbered = {r: cells for r, cells in rows.items() if 0 in cells and re.fullmatch(r"\d{1,3}\.?", cells[0]["text"].strip())}
        if len(numbered) < 5:
            continue
        header = " ".join(c["text"] for r in sorted(rows) if r not in numbered for c in rows[r].values())
        if QA_HEADER.search(header):
            stats["skipped_qa_tables"] += 1
            continue
        yield t, numbered


def requirement_like(text: str) -> bool:
    """A numbered table row is a requirement only if it reads like one, not like a label ("RFP Issuance Date")."""
    return "?" in text or modality(text) != "unknown" or len(text.split()) >= pack.get("table_row_min_words")   # D-014: pack setting


def extract(cdr: dict, page_text: dict[int, str], tender_id: str, run_id: str | None = None,
            region_text: Callable[[int, list], str] | None = None) -> tuple[list[dict], dict]:
    """(extracted-requirement items, stats). region_text(page, bbox) returns the text layer inside a box."""
    run_id = run_id or str(uuid.uuid4())
    vid = cdr["document_version_id"]
    scores = {p["page"]: p["quality"]["score"] for p in cdr["pages"]}
    no_text = {p["page"] for p in cdr["pages"] if p["text_source"] == "none"}
    running = context.running_lines(cdr)
    leads = context.lead_ins(cdr, running)
    table_leads = context.table_lead_ins(cdr, running)
    items, seen = [], set()
    stats = {"candidates": 0, "dropped_unverified": 0, "dropped_duplicate": 0, "from_tables": 0, "verified_in_box": 0,
             "skipped_label_rows": 0, "skipped_qa_tables": 0, "skipped_running_lines": 0, "with_lead_in": 0,
             "list_items_from_lead_in": 0, "lead_in_unverified": 0, "informational": 0}

    def verify(text, page, bbox):
        ver = check_quote(text, page_text.get(page, ""))
        if ver == "unverified" and region_text and bbox:
            ver = check_quote(text, region_text(page, bbox))
            stats["verified_in_box"] += ver != "unverified"
        return ver

    def lead_source(lead):
        """The lead-in as a second, verified source; None when it cannot be found on its page."""
        if not lead:
            return None
        q = context.flat(lead["text"])
        ver = verify(q, lead["page"], lead.get("bbox"))
        if ver == "unverified":
            stats["lead_in_unverified"] += 1
            return None
        return {"document_version_id": vid, "page": lead["page"], "bbox": lead.get("bbox"), "block_id": lead.get("block_id"),
                "table_id": None, "row": None, "quote": q, "verification": ver, "source_url": None}

    def add(item, page, bbox, block_id, table_id, row, section_path, lead=None, need_lead=False):
        stats["candidates"] += 1
        ls = lead_source(lead)
        if need_lead and ls is None:
            stats["dropped_unverified"] += 1
            return
        text = context.with_lead(ls["quote"], item) if ls else item
        key = re.sub(r"\W+", " ", text.lower()).strip()
        if key in seen:
            stats["dropped_duplicate"] += 1
            return
        ver = verify(item, page, bbox)
        if ver == "unverified":
            stats["dropped_unverified"] += 1
            return
        seen.add(key)
        cat = categorize(section_path, text)
        mod = item_modality(item, ls["quote"] if ls else None)
        stats["with_lead_in"] += ls is not None
        stats["informational"] += mod == "informational"
        sources = [{"document_version_id": vid, "page": page, "bbox": bbox, "block_id": block_id, "table_id": table_id,
                    "row": row, "quote": item, "verification": ver, "source_url": None}]
        items.append({
            "requirement_id": str(uuid.uuid4()), "tender_id": tender_id, "category": cat,
            "subcategory": (" > ".join(section_path))[:300] or None, "attribute": f"obligation.{cat}",
            "text": text, "normalized": None, "modality": mod, "disqualifying": bool(REJECTION.search(text)), "marks": None,
            "proof_required": [], "response_scheme": None, "order_key": f"{page:04d}.{len(items):05d}",
            "sources": sources + ([ls] if ls else []),
            "confidence": confidence(ver, scores.get(page, 1.0), None), "needs_review": True,
            "review_status": "pending", "run_id": run_id})

    for t, numbered in _serial_tables(cdr, stats):
        lead = table_leads.get(t["table_id"])
        for r, cells in sorted(numbered.items()):
            parts = [re.sub(r"\s+", " ", cells[k]["text"]).strip() for k in sorted(cells) if k > 0 and cells[k]["text"].strip()]
            if not parts:
                continue
            body = parts[0]
            if not requirement_like(body):
                stats["skipped_label_rows"] += 1
                continue
            page = cells[0].get("page") or t["pages"][0]
            if page in no_text:
                continue
            box = cells[min(k for k in cells if k > 0)].get("bbox")
            stats["from_tables"] += 1
            add(body, page, box, None, t["table_id"], r, t.get("section_path") or [], lead=lead)

    introducing = {lead["block_id"] for lead in leads.values()} | {lead["block_id"] for lead in table_leads.values()}
    for b in cdr["blocks"]:
        if b["type"] not in ("paragraph", "list_item") or b["page"] in no_text:
            continue
        if context.is_running(b["text"], running):
            stats["skipped_running_lines"] += 1
            continue
        path = b.get("section_path") or []
        lead = leads.get(b["block_id"]) if b["type"] == "list_item" else None
        own = [s for s in _sentences(b["text"]) if (MANDATORY.search(s) or PREFERRED.search(s)) and not NEGATIVE_ONLY.match(s)]
        if b["block_id"] in introducing:            # its lead-in sentence travels with every item under it
            own = [s for s in own if not s.rstrip().endswith(":")]
        for s in own:
            add(s, b["page"], b["bbox"], b["block_id"], None, None, path)
        if not own and lead is not None and modality(lead["text"]) != "unknown":
            item = context.flat(b["text"])
            if len(item.split()) >= 2 and 4 <= len(item) <= MAX_CHARS and not item.endswith(":"):   # an introducer travels with its items
                stats["list_items_from_lead_in"] += 1
                add(item, b["page"], b["bbox"], b["block_id"], None, None, path, lead=lead, need_lead=True)
    items.sort(key=lambda i: i["order_key"])
    stats["items"] = len(items)
    stats["by_category"] = {}
    for i in items:
        stats["by_category"][i["category"]] = stats["by_category"].get(i["category"], 0) + 1
    return items, stats
