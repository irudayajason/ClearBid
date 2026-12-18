"""GeM metadata extractor (P3-02): pairing by position, quotes checked against the text layer, nothing invented."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from docintel import gem_fields

VID = "33333333-3333-4333-8333-333333333333"
TID = "22222222-2222-4222-8222-222222222222"
SCHEMAS = Path(__file__).resolve().parents[2] / "contracts" / "schemas"


def cell(row, col, text, page=1, box=(40, 100, 260, 120)):
    return {"row": row, "col": col, "text": text, "page": page, "bbox": list(box), "rowspan": 1, "colspan": 1, "is_header": False}


def cdr(rows, blocks=(), score=1.0):
    """A CDR with one two-column GeM table; rows are (label, value) as Docling gives them."""
    cells = []
    for r, (lab, val) in enumerate(rows):
        cells += [cell(r, 0, lab, box=(45, 100 + 30 * r, 260, 120 + 30 * r)), cell(r, 1, val, box=(276, 100 + 30 * r, 540, 120 + 30 * r))]
    return {"schema_version": "1.0.0", "document_version_id": VID, "sha256": "a" * 64,
            "parser": {"name": "docling", "version": "2.145.0", "config_hash": None},
            "pages": [{"page": 1, "width": 595, "height": 842, "text_source": "native", "quality": {"score": score, "flags": []}}],
            "blocks": [{"block_id": f"b-1-{i}", "type": "paragraph", "page": 1, "order": i, "bbox": [340, 60, 550, 90], "text": t,
                        "section_path": [], "confidence": None} for i, t in enumerate(blocks, 1)],
            "tables": [{"table_id": "t-1-1", "pages": [1], "n_rows": len(rows), "n_cols": 2, "cells": cells}],
            "coverage": {"pages_total": 1, "pages_ok": 1, "failed_pages": []}}


def by_key(items):
    return {i["attribute"].removeprefix("gem."): i for i in items}


def validator():
    reg, target = Registry(), None
    for p in SCHEMAS.glob("*.json"):
        s = json.loads(p.read_text(encoding="utf-8"))
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        if p.name.startswith("extracted-requirement"):
            target = s
    return Draft202012Validator(target, registry=reg, format_checker=FormatChecker())


DOC = cdr([("(cid:12)(cid:40) /Bid End Date/Time", "20-07-2026 15:00:00"),
           ("बोली /Bid Opening\nDate/Time", "20-07-2026 15:30:00"),
           ("/Minimum Average Annual Turnover of the bidder (For 3 Years)", "1200 Lakh (s)"),
           ("/MSE Relaxation for Years of Experience and Turnover", "No")],
          blocks=["(cid:3) /Bid Number: GEM/2026/B/7721392 /Dated: 29-06-2026", "/Advisory Bank State Bank of India /EMD Amount 10000000"])
TEXT = {1: "(cid:3) /Bid Number: GEM/2026/B/7721392 /Dated: 29-06-2026\n(cid:12)(cid:40) /Bid End Date/Time 20-07-2026 15:00:00\n"
           "बोली /Bid Opening\n20-07-2026 15:30:00\nDate/Time\n/Minimum Average Annual 1200 Lakh (s)\nTurnover of the bidder (For 3 Years)\n"
           "/MSE Relaxation for Years of No\nExperience and Turnover\n/Advisory Bank State Bank of India /EMD Amount 10000000"}


def test_detects_gem_bid_only():
    assert gem_fields.is_gem_bid(DOC)
    assert not gem_fields.is_gem_bid(cdr([("Scope", "Consent platform")], blocks=["Request for Proposal"]))


def test_pairs_table_values_by_position_and_quotes_with_label():
    f = by_key(gem_fields.extract(DOC, TEXT, TID))
    end = f["bid_end"]
    assert end["normalized"] == {"operator": "eq", "value": "2026-07-20T15:00:00", "unit": "IST"}
    assert end["sources"][0]["quote"] == "Bid End Date/Time 20-07-2026 15:00:00" and end["sources"][0]["verification"] == "verbatim"
    assert end["sources"][0]["bbox"] == [45, 100, 540, 120] and end["sources"][0]["table_id"] == "t-1-1"
    assert f["bid_opening"]["normalized"]["value"] == "2026-07-20T15:30:00"          # value printed apart from its label (KI-06)
    assert f["min_avg_turnover"]["normalized"] == {"operator": "gte", "value": 1200, "unit": "INR lakh"}
    assert f["min_avg_turnover"]["text"].endswith("1200 Lakh (s)") and f["min_avg_turnover"]["modality"] == "mandatory"
    assert f["mse_relaxation"]["normalized"]["value"] == "No"


def test_inline_block_fields():
    f = by_key(gem_fields.extract(DOC, TEXT, TID))
    assert f["bid_number"]["normalized"]["value"] == "GEM/2026/B/7721392"
    assert f["bid_number"]["sources"][0]["quote"] == "Bid Number: GEM/2026/B/7721392"
    assert f["emd_amount"]["normalized"] == {"operator": "eq", "value": 10000000, "unit": "INR"} and f["emd_amount"]["category"] == "emd"


def test_value_only_quote_is_weaker_evidence():
    f = by_key(gem_fields.extract(DOC, TEXT, TID))
    assert f["bid_opening"]["sources"][0]["quote"] == "20-07-2026 15:30:00"            # label not contiguous in the text layer
    assert f["bid_opening"]["confidence"] < f["bid_end"]["confidence"]


def test_absent_fields_are_not_stated_never_guessed():
    f = by_key(gem_fields.extract(DOC, TEXT, TID))
    est = f["estimated_value"]
    assert est["modality"] == "not_stated" and est["sources"] == [] and est["normalized"] is None
    assert f["epbg_percent"]["modality"] == "not_stated"


def test_quote_not_in_text_layer_is_unverified_and_flagged():
    f = by_key(gem_fields.extract(DOC, {1: "unrelated text"}, TID))
    assert f["bid_end"]["sources"][0]["verification"] == "unverified"
    assert f["bid_end"]["confidence"] == 0.0 and f["bid_end"]["needs_review"] is True


def test_money_and_dates_always_need_review_even_when_verified():
    f = by_key(gem_fields.extract(DOC, TEXT, TID))
    assert f["bid_end"]["needs_review"] and f["emd_amount"]["needs_review"]
    assert f["organisation"]["modality"] == "not_stated" or not f["organisation"]["needs_review"]


def test_items_match_the_contract_and_share_the_run_id():
    items = gem_fields.extract(DOC, TEXT, TID, run_id="44444444-4444-4444-8444-444444444444")
    v = validator()
    assert all(not list(v.iter_errors(i)) for i in items)
    assert {i["run_id"] for i in items} == {"44444444-4444-4444-8444-444444444444"}
    assert len(items) == len(gem_fields.FIELDS) and len({i["requirement_id"] for i in items}) == len(items)
