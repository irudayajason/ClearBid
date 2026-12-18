"""Section-aware windows over a canonical document (P4-01, ADR-010 exhaustive; promoted from experiments/windows.py).

The model never sees raw page text. It sees numbered text units in reading order, so every item it reports names
the unit it came from, and the quote can be checked against that unit and its place on the page:

- a unit is a paragraph, list item or heading block, or one table row (cells joined with " | "); question-and-answer
  tables (pre-bid queries and replies) are left out, as in the rules (D-004);
- units are grouped into windows of about WINDOW_CHARS characters (about 1,500 tokens, E-03 and E-05);
- a window closes early at a new top-level section once it is at least MIN_FILL full, so sections stay together;
- the next window repeats the last OVERLAP share of units, so a requirement split across a boundary is seen whole once;
- a section line ("## Section: A > B") is printed wherever the section changes, so the model knows the context.
Every unit lands in at least one window: a unit larger than a window gets a window of its own.

P4-03 (D-007): each unit also carries its kind, whether it is a running header or footer, and its lead-in (the
sentence ending with ":" that introduces a list item or a table). These are used after the model answers; what the
model reads is unchanged, so cached answers stay valid.
"""
import re
from dataclasses import dataclass, field

from docintel import context
from docintel.obligations import QA_HEADER

WINDOW_CHARS = 6000
OVERLAP = 0.15
MIN_FILL = 0.5
TEXT_TYPES = ("paragraph", "list_item", "heading")


@dataclass
class Unit:
    uid: str
    page: int
    top: float
    text: str
    section_path: list[str]
    bbox: list | None
    block_id: str | None = None
    table_id: str | None = None
    row: int | None = None
    cells: list = field(default_factory=list)     # table rows: [{"page", "bbox", "text"}] for in-box quote checks
    kind: str = "paragraph"                       # paragraph | list_item | heading | row
    running: bool = False                         # a header or footer repeated on many pages
    lead: dict | None = None                      # {"page", "bbox", "block_id", "text"} of the sentence ending with ":"


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _lead(b: dict | None) -> dict | None:
    return {"page": b["page"], "bbox": b.get("bbox"), "block_id": b["block_id"], "text": _flat(b["text"])} if b else None


def units(cdr: dict) -> list[Unit]:
    """Paragraphs, list items, headings and table rows in reading order (page, then top of the box)."""
    no_text = {p["page"] for p in cdr["pages"] if p.get("text_source") == "none"}
    running = context.running_lines(cdr)
    leads = context.lead_ins(cdr, running)
    table_leads = context.table_lead_ins(cdr, running)
    raw = []
    for b in cdr["blocks"]:
        if b["type"] in TEXT_TYPES and b["page"] not in no_text and _flat(b["text"]):
            bb = b.get("bbox")
            raw.append(Unit("", b["page"], bb[1] if bb else 0.0, _flat(b["text"]), b.get("section_path") or [], bb, block_id=b["block_id"],
                            kind=b["type"], running=context.is_running(b["text"], running), lead=_lead(leads.get(b["block_id"]))))
    for t in cdr["tables"]:
        rows: dict[int, list] = {}
        for c in t["cells"]:
            rows.setdefault(c["row"], []).append(c)
        header = " ".join(c["text"] for c in t["cells"] if c.get("is_header") or c["row"] == min(rows))
        if QA_HEADER.search(header):             # bidders' questions and the buyer's replies: SF-02, not requirements
            continue
        for r, cells in sorted(rows.items()):
            cells = sorted(cells, key=lambda c: c["col"])
            kept = [c for c in cells if _flat(c["text"])]
            if not kept:
                continue
            page = kept[0].get("page") or t["pages"][0]
            if page in no_text:
                continue
            boxes = [c["bbox"] for c in kept if c.get("bbox") and (c.get("page") or page) == page]
            bbox = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)] if boxes else None
            raw.append(Unit("", page, bbox[1] if bbox else 0.0, " | ".join(_flat(c["text"]) for c in kept), t.get("section_path") or [],
                            bbox, table_id=t["table_id"], row=r,
                            cells=[{"page": c.get("page") or page, "bbox": c.get("bbox"), "text": _flat(c["text"])} for c in kept],
                            kind="row", lead=_lead(table_leads.get(t["table_id"]))))
    raw.sort(key=lambda u: (u.page, u.top))
    for i, u in enumerate(raw):
        u.uid = f"u{i:05d}"
    return raw


def _top(u: Unit) -> str:
    return u.section_path[0] if u.section_path else ""


def windows(us: list[Unit], size: int = WINDOW_CHARS, overlap: float = OVERLAP, min_fill: float = MIN_FILL) -> list[list[Unit]]:
    out, cur, n = [], [], 0
    for u in us:
        cost = len(u.text) + 12
        new_section = cur and _top(u) != _top(cur[-1]) and n >= size * min_fill
        if cur and (n + cost > size or new_section):
            out.append(cur)
            keep, k = [], 0
            if not new_section:                       # a fresh section needs no tail from the previous one
                for prev in reversed(cur):
                    if k + len(prev.text) > size * overlap:
                        break
                    keep.insert(0, prev)
                    k += len(prev.text) + 12
            cur, n = keep, k
        cur.append(u)
        n += cost
    if cur:
        out.append(cur)
    return out


def render(window: list[Unit]) -> str:
    """The text the model reads: section lines, then one line per unit with its id and page."""
    lines, last = [], None
    for u in window:
        path = " > ".join(u.section_path)
        if path != last:
            lines.append(f"## Section: {path or '(no heading)'}")
            last = path
        lines.append(f"[{u.uid}] (p. {u.page}{', table row' if u.table_id else ''}) {u.text}")
    return "\n".join(lines)
