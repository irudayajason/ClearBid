"""Bid checklist: what the bid must contain (FR-31; P4-03, D-007). Rules only, no model.

Three sources, each name a quote verified against the PDF (whole page, or the cell's own box):

1. Bid documents: a numbered table that a lead-in or heading says the bid must contain ("Eligibility and Technical Bid
   must contain the following:", "Guidelines for submission details") and that has a column naming the form or
   annexure to use (BoB RFP Annexure 01, 18 rows).
2. Eligibility proofs: the "supporting documents" column of an eligibility table, each with the criterion it proves
   (BoB RFP Annexure 02 A). Unnumbered rows continue the row above; letter rows ("A General") are group names.
3. Money: EMD and ePBG from the GeM bid's own fields (docintel.gem_fields), when the bid states them.

Every item starts "pending" with no owner; people set status and owner in the hub (FR-32).
"""
import re
import uuid
from typing import Callable

from aiengine.validate import check_quote
from docintel import context

VERSION = "0.1.0"
SERIAL = re.compile(r"\d{1,3}\.?")
BULLETS = re.compile(r"[\u00b7\u2022\u25aa\u25cf\u2023\u2043\uf0b7\uf0a7\uf0d8\ufffd]+")   # bullets: middle dot, bullet, squares, private-use glyphs, replacement char
GROUP_ROW = re.compile(r"[A-Z]\.?")
SUBMISSION = re.compile(r"\b(must|shall|should|to be|is to)\b[^:]{0,80}?\b(contain|include|submit|enclose|attach|upload)|\bchecklist\b|"
                        r"\bsubmission details\b|\bdocuments? (to be|required)\b|\bbid (shall|must|should) (contain|include)", re.I)
FORM_HEADER = re.compile(r"\b(per?forma|proforma|format|annexure|form)\b", re.I)
PROOF_HEADER = re.compile(r"\bsupporting\b|\bproof\b|\bdocuments? (required|to be (submitted|attached|enclosed))\b", re.I)
CRITERIA_HEADER = re.compile(r"\b(criteria|criterion|eligibility)\b", re.I)
MONEY = {"gem.emd_amount": "Earnest money deposit (EMD)", "gem.epbg_percent": "Performance bank guarantee (ePBG)"}


def _rows(t: dict) -> dict[int, dict[int, dict]]:
    rows: dict[int, dict[int, dict]] = {}
    for c in t["cells"]:
        rows.setdefault(c["row"], {})[c["col"]] = c
    return rows


def _header(rows: dict) -> dict[int, str]:
    first = min(rows)
    return {k: context.flat(c["text"]) for k, c in rows[first].items()}


def _serial(cells: dict) -> str | None:
    s = context.flat(cells.get(0, {}).get("text"))
    return s.rstrip(".") if SERIAL.fullmatch(s) else None


def extract(cdr: dict, page_text: dict[int, str], tender_id: str, run_id: str | None = None,
            region_text: Callable[[int, list], str] | None = None, gem_items: list[dict] | None = None) -> tuple[list[dict], dict]:
    """(checklist-item dicts, stats)."""
    run_id = run_id or str(uuid.uuid4())
    vid = cdr["document_version_id"]
    running = context.running_lines(cdr)
    leads = context.table_lead_ins(cdr, running)
    items, seen = [], set()
    stats = {"bid_documents": 0, "eligibility_proof": 0, "money": 0, "dropped_unverified": 0, "duplicate": 0, "tables_used": 0}

    def check(q: str, page: int, bbox) -> str:
        ver = check_quote(q, page_text.get(page, ""))
        if ver == "unverified" and region_text and bbox:
            ver = check_quote(q, region_text(page, bbox))
        return ver

    def sources(cell: dict, t: dict, row: int) -> list[dict]:
        """The cell's text as verified quotes: one quote when the whole cell verifies. A cell whose bullets are unreadable
        glyphs ("Bid Security (EMD) from Bidder: <glyph> Transaction...") gives one quote per readable leading part,
        each verified on its own; nothing is joined into text the page does not hold."""
        q = context.flat(cell["text"])
        page = cell.get("page") or t["pages"][0]
        parts = [q]
        if check(q, page, cell.get("bbox")) == "unverified":
            parts = [x.strip() for x in BULLETS.split(q) if x.strip()]
            if len(parts) < 2:
                return []
        out = []
        for x in parts:
            ver = check(x, page, cell.get("bbox")) if len(x) >= 4 else "unverified"
            if ver == "unverified":
                break
            out.append({"document_version_id": vid, "page": page, "bbox": cell.get("bbox"), "block_id": None, "table_id": t["table_id"],
                        "row": row, "quote": x, "verification": ver, "source_url": None})
        return out

    def name_of(srcs: list[dict]) -> str:
        return " • ".join(x["quote"] for x in srcs)

    def add(group, name, sources, serial=None, form_ref=None, for_requirement=None):
        k = (group, context.norm(name), context.norm(for_requirement))
        if k in seen:
            stats["duplicate"] += 1
            return
        seen.add(k)
        stats[group] += 1
        p = sources[0]
        items.append({"checklist_item_id": str(uuid.uuid4()), "tender_id": tender_id, "group": group, "name": name,
                      "serial": serial, "form_ref": form_ref, "for_requirement": for_requirement, "sources": sources,
                      "status": "pending", "owner": None, "needs_review": True, "run_id": run_id,
                      "order_key": f"{p['page']:04d}.{len(items):04d}"})

    for t in cdr["tables"]:
        rows = _rows(t)
        if len(rows) < 3:
            continue
        head = _header(rows)
        lead = leads.get(t["table_id"])
        about = " ".join([lead["text"] if lead else "", *(t.get("section_path") or [])])
        proof_col = next((k for k, h in head.items() if k > 0 and PROOF_HEADER.search(h)), None)
        crit_col = next((k for k, h in head.items() if k > 0 and CRITERIA_HEADER.search(h) and k != proof_col), None)
        form_col = next((k for k, h in sorted(head.items(), reverse=True) if k > 1 and FORM_HEADER.search(h)), None)
        numbered = [r for r in sorted(rows) if r != min(rows) and _serial(rows[r])]
        if len(numbered) < 3:
            continue

        if proof_col is not None and crit_col is not None:            # eligibility table: one proof per criterion
            stats["tables_used"] += 1
            groups = _continued(rows, proof_col, crit_col)
            for r, parts in groups:
                per_cell = [sources(c, t, rr) for rr, c in parts["proof"]]
                if not per_cell or not all(per_cell):
                    stats["dropped_unverified"] += bool(parts["proof"])
                    continue
                srcs = [x for cell_srcs in per_cell for x in cell_srcs]
                crit = " ".join(context.flat(c["text"]) for _, c in parts["crit"]) or None
                add("eligibility_proof", " ".join(name_of(cs) for cs in per_cell), srcs, serial=parts["serial"], for_requirement=crit)
            continue

        if form_col is not None and SUBMISSION.search(about):          # submission table: one document per row
            stats["tables_used"] += 1
            name_col = min(k for k in head if k > 0)
            for r in numbered:
                cells = rows[r]
                if name_col not in cells or not context.flat(cells[name_col]["text"]):
                    continue
                srcs = sources(cells[name_col], t, r)
                if not srcs:
                    stats["dropped_unverified"] += 1
                    continue
                name = name_of(srcs)
                form = None
                if form_col in cells and context.flat(cells[form_col]["text"]):
                    fs = sources(cells[form_col], t, r)
                    if fs:
                        srcs = srcs + fs
                        form = name_of(fs)
                add("bid_documents", name, srcs, serial=_serial(cells), form_ref=form)

    for g in gem_items or []:
        label = MONEY.get(g.get("attribute"))
        n = g.get("normalized") or {}
        if label and g.get("sources") and g.get("modality") != "not_stated" and n.get("value") not in (None, 0, 0.0):
            add("money", label, g["sources"][:1], form_ref=g["text"])
    return items, stats


def _continued(rows: dict, proof_col: int, crit_col: int) -> list[tuple[int, dict]]:
    """Numbered rows with the unnumbered rows under them (a criterion that spills onto the next row); letter rows end a run."""
    out, cur, group = [], None, ""
    for r in sorted(rows):
        if r == min(rows):
            continue
        cells = rows[r]
        serial = _serial(cells)
        first = context.flat(cells.get(0, {}).get("text"))
        if serial:
            cur = {"serial": f"{group}{serial}", "proof": [], "crit": []}
            out.append((r, cur))
        elif GROUP_ROW.fullmatch(first):            # "A General", "B Financial": numbering restarts under each group
            group, cur = first.rstrip("."), None
            continue
        elif cur is None:
            continue
        for col, key in ((proof_col, "proof"), (crit_col, "crit")):
            c = cells.get(col)
            if c and context.flat(c["text"]):
                cur[key].append((r, c))
    return out
