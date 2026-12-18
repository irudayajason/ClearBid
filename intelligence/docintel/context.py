"""Context shared by the rules, the model pass and the checklist (P4-03, D-007). No model, no guessing.

- Running lines: a header or footer that repeats on RUNNING_MIN_PAGES or more pages ("RFP for Selection of Vendor…") is
  not tender content. Digits are ignored when comparing, so "Page 12 of 214" and "Page 13 of 214" are the same line.
- Lead-ins: a list item, or a table, whose nearest preceding text in the same section ends with ":" belongs to that
  sentence ("The bidder shall deliver, at a minimum:" followed by bullets). The walk back passes over other list
  items and running lines only; a heading or an ordinary paragraph ends it.
- Buyer terms: clauses about the buyer's own rights, notices and addresses, mergers, and definitions. They are kept,
  but they are not something the bidder must do (modality "informational").
"""
import re

RUNNING_MIN_PAGES = 5
MAX_WALK = 60          # list items to walk back over when looking for a lead-in
TEXT_TYPES = ("paragraph", "list_item", "heading")

BIDDER_DUTY = re.compile(r"\b(bidders?|vendors?|service providers?|selected bidder|successful bidder|contractor|supplier|oem|agency|"
                         r"system integrator|si)\b[^.;]{0,80}?\b(shall|must|should|will be required|has to|have to|is required|are required|"
                         r"needs? to|undertakes?|agrees?)\b", re.I)
BUYER_RIGHT = re.compile(r"\b(the\s+)?(bank|buyer|purchaser|bob)('s)?\s+(reserves?|retains?|may\b|has the (sole )?right|have the right|"
                         r"shall (have|be entitled|not be|reserve|be at liberty)|will (not|have)|is (not|entitled|under no)|at its (sole )?discretion|"
                         r"does not|is free|can\b)|\bdecision of the (bank|buyer|purchaser) (shall|will) be final", re.I)
# Where letters and notices go, not what the bidder must do. "Observations shall be addressed" (dealt with) and "provide
# your email address" are duties, so the subject must be correspondence (found in the 26 Nov sample).
NOTICE = re.compile(r"\b(letters?|communications?|correspondence|queries|notices?)\b[^.;]{0,40}\baddressed to\b|"
                    r"\bnotices? (to|shall|will) be (sent|given|delivered)\b|\bchange (the|its) (address|e-?mail|fax)", re.I)
MERGER = re.compile(r"\b(merger|amalgamation|takeover|change of ownership|reconstruction)\b", re.I)
DEFINITION = re.compile(r"^[\"“'‘]?[A-Z][\w /&().-]{1,60}[\"”'’]?\s+(shall\s+)?(means?|refers? to)\b")


def norm(s: str | None) -> str:
    return re.sub(r"\W+", " ", (s or "").lower()).strip()


def line_key(s: str | None) -> str:
    return re.sub(r"\d+", "#", norm(s))


def running_lines(cdr: dict) -> set[str]:
    """line_key() of every text block that repeats on RUNNING_MIN_PAGES or more pages."""
    pages: dict[str, set[int]] = {}
    for b in cdr["blocks"]:
        k = line_key(b.get("text"))
        if b.get("type") in TEXT_TYPES and len(k) >= 15:
            pages.setdefault(k, set()).add(b["page"])
    return {k for k, p in pages.items() if len(p) >= RUNNING_MIN_PAGES}


def is_running(text: str | None, running: set[str]) -> bool:
    return line_key(text) in running


def _top(b: dict) -> float:
    bb = b.get("bbox")
    return bb[1] if bb else 0.0


def ordered(cdr: dict) -> list[dict]:
    """Text blocks in reading order (page, then top of the box), the order the model's units use."""
    return sorted((b for b in cdr["blocks"] if b.get("type") in TEXT_TYPES and (b.get("text") or "").strip()),
                  key=lambda b: (b["page"], _top(b)))


def _ends_lead(text: str) -> bool:
    return (text or "").rstrip().endswith(":")


def _walk_back(blocks: list[dict], i: int, path: list, running: set[str]) -> dict | None:
    steps = 0
    for j in range(i - 1, -1, -1):
        p = blocks[j]
        if is_running(p["text"], running):
            continue
        if p["type"] == "heading" or (p.get("section_path") or []) != path:
            return None
        if _ends_lead(p["text"]):
            return p
        if p["type"] != "list_item":
            return None
        steps += 1
        if steps > MAX_WALK:
            return None
    return None


def lead_ins(cdr: dict, running: set[str] | None = None) -> dict[str, dict]:
    """{list item block_id: its lead-in block}."""
    running = running if running is not None else running_lines(cdr)
    blocks = ordered(cdr)
    out = {}
    for i, b in enumerate(blocks):
        if b["type"] == "list_item" and not is_running(b["text"], running):
            lead = _walk_back(blocks, i, b.get("section_path") or [], running)
            if lead is not None:
                out[b["block_id"]] = lead
    return out


def table_lead_ins(cdr: dict, running: set[str] | None = None) -> dict[str, dict]:
    """{table_id: the text block that introduces it}, when the nearest text before the table ends with ":"."""
    running = running if running is not None else running_lines(cdr)
    blocks = ordered(cdr)
    out = {}
    for t in cdr["tables"]:
        first = t["pages"][0]
        tops = [c["bbox"][1] for c in t["cells"] if c.get("bbox") and (c.get("page") or first) == first]
        pos = (first, min(tops) if tops else 0.0)
        before = [b for b in blocks if (b["page"], _top(b)) < pos and not is_running(b["text"], running)]
        if before and before[-1]["type"] != "heading" and _ends_lead(before[-1]["text"]) and before[-1]["page"] >= first - 1:
            out[t["table_id"]] = before[-1]
    return out


def flat(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def with_lead(lead_text: str, item: str) -> str:
    return f"{flat(lead_text)} {flat(item)}"


def buyer_term(text: str) -> bool:
    """True for the buyer's own rights, notices, mergers and definitions, unless the text also puts a duty on the bidder."""
    t = flat(text)
    if BIDDER_DUTY.search(t):
        return False
    return bool(BUYER_RIGHT.search(t) or NOTICE.search(t) or MERGER.search(t) or DEFINITION.match(t))
