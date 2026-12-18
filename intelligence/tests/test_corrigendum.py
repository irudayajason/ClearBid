"""P4-04 (decision D-010): amendments from a corrigendum - existing/amended tables, "read as" sentences, date changes."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from docintel import corrigendum

SCHEMAS = Path(__file__).resolve().parents[2] / "contracts" / "schemas"
VID = "44444444-4444-4444-8444-444444444444"
TID = "22222222-2222-4222-8222-222222222222"

HEAD = ["S. No.", "RFP Page No.", "Clause No.", "Existing Clause", "Amended Clause"]
ROWS = [["1", "77", "4.2 (b)", "The bidder should have average annual turnover of Rs. 12 Crore",
         "The bidder should have average annual turnover of Rs. 10 Crore"],
        ["2", "", "Annexure 9", "Format as per Annexure 9", "Format as per revised Annexure 9 attached"],
        ["3", "34", "6.1", "Bid validity 90 days", ""]]                     # empty amended cell: no amendment
SENTENCES = ["Corrigendum No. 1 to RFP Ref. BCC/DPDP/2025",
             "Clause 7.3 of the RFP shall be read as: The bidder shall provide on-site support for 3 years.",
             "The last date of bid submission is extended to 15.03.2026 at 3:00 PM."]


def cdr(head=HEAD, rows=ROWS, blocks=SENTENCES):
    cells = [{"row": 0, "col": c, "text": h, "page": 1, "bbox": [40 + 100 * c, 100, 130 + 100 * c, 120]} for c, h in enumerate(head)]
    for r, row in enumerate(rows, 1):
        cells += [{"row": r, "col": c, "text": v, "page": 1, "bbox": [40 + 100 * c, 100 + 30 * r, 130 + 100 * c, 120 + 30 * r]}
                  for c, v in enumerate(row)]
    return {"schema_version": "1.0.0", "document_version_id": VID, "sha256": "a" * 64,
            "parser": {"name": "docling", "version": "2.145.0", "config_hash": None},
            "pages": [{"page": 1, "width": 595, "height": 842, "text_source": "native", "quality": {"score": 1.0, "flags": []}}],
            "blocks": [{"block_id": f"b-1-{i}", "type": "paragraph", "page": 1, "order": i, "bbox": [40, 600 + 20 * i, 550, 615 + 20 * i],
                        "text": t, "section_path": [], "confidence": None} for i, t in enumerate(blocks, 1)],
            "tables": [{"table_id": "t-1-1", "pages": [1], "n_rows": len(rows) + 1, "n_cols": len(head), "cells": cells}] if rows else [],
            "coverage": {"pages_total": 1, "pages_ok": 1, "failed_pages": []}}


def page_text(c):
    return {1: "\n".join([b["text"] for b in c["blocks"]] + [x["text"] for t in c["tables"] for x in t["cells"]])}


def validator():
    reg, target = Registry(), None
    for p in SCHEMAS.glob("*.json"):
        s = json.loads(p.read_text(encoding="utf-8"))
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        if p.name == "amendment.schema.json":
            target = s
    return Draft202012Validator(target, registry=reg, format_checker=FormatChecker())


def test_table_rows_sentences_and_dates_become_amendments():
    c = cdr()
    assert corrigendum.is_corrigendum(c)
    items, stats = corrigendum.extract(c, page_text(c), TID, "55555555-5555-4555-8555-555555555555")
    v = validator()
    assert all(list(v.iter_errors(i)) == [] for i in items), [e.message for i in items for e in v.iter_errors(i)][:3]
    table = [i for i in items if i["sources"][0]["table_id"]]
    assert [(i["serial"], i["refers_to"]["page"], i["refers_to"]["clause"]) for i in table] == [("1", 77, "4.2"), ("2", None, "Annexure 9")]
    assert table[0]["existing_text"].endswith("Rs. 12 Crore") and table[0]["amended_text"].endswith("Rs. 10 Crore")
    assert stats["table_rows"] == 2                                            # the row with an empty amended cell is skipped
    read_as = next(i for i in items if i["refers_to"]["clause"] == "7.3")
    assert read_as["amended_text"].startswith("The bidder shall provide on-site support") and read_as["kind"] == "clause_change"
    date = next(i for i in items if i["kind"] == "date_change")
    assert date["normalized"] == {"operator": "eq", "value": "2026-03-15T15:00:00", "unit": "IST", "field": "submission_at"}
    assert all(i["sources"][0]["verification"] == "verbatim" for i in items)


def test_amended_text_not_in_the_text_layer_is_dropped():
    c = cdr()
    items, stats = corrigendum.extract(c, {1: "unrelated text"}, TID)
    assert items == [] and stats["dropped_unverified"] >= 3


def test_an_ordinary_document_is_not_a_corrigendum():
    plain = cdr(head=["Sr", "Item", "Quantity"], rows=[["1", "Laptop", "10"]], blocks=["Request for Proposal for laptops"])
    assert not corrigendum.is_corrigendum(plain)
    assert corrigendum.extract(plain, page_text(plain), TID)[0] == []
