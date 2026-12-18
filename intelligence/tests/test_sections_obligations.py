"""Document outline levels (sections.py) and rule-based requirement candidates (obligations.py)."""
from docintel.obligations import categorize, extract, modality
from docintel.sections import assign, outline

VID = "33333333-3333-4333-8333-333333333333"
TID = "22222222-2222-4222-8222-222222222222"


def test_levels_follow_numbering_not_the_parser():
    heads = ["Request for Proposal", "1. Introduction", "1.5 Pre-Qualification", "Payment Protection Clause", "2.2.17 Finacle Customisation",
             "4. 10% Retention Amount", "2. Evaluation process", "Annexure 02 - Evaluation Terms", "A. Eligibility Criteria Compliance"]
    assert assign(heads) == [1, 1, 2, 3, 3, 4, 1, 1, 2]
    #  "4. 10% Retention" is an item inside 2.2.17 (chapter 2 is next, not 4), so it nests; annexures start a top level
    assert assign(["Annexure 20 - Integrity Pact", "Section 1 - Commitments", "Annexure 21 - SLA", "1. Definitions", "1.1 Terms"]) == [1, 2, 1, 2, 3]
    assert assign(["Section 1 - General", "1. Scope"]) == [1, 1]


def test_outline_lists_headings_with_pages():
    cdr = {"blocks": [{"block_id": "b1", "type": "heading", "page": 3, "text": "1. Introduction"},
                      {"block_id": "b2", "type": "paragraph", "page": 3, "text": "body"},
                      {"block_id": "b3", "type": "heading", "page": 5, "text": "1.1 Scope"}]}
    assert outline(cdr) == [{"title": "1. Introduction", "level": 1, "page": 3, "block_id": "b1"},
                            {"title": "1.1 Scope", "level": 2, "page": 5, "block_id": "b3"}]


def test_modality_from_words_never_guessed():
    assert modality("The bidder shall submit the EMD.") == "mandatory"
    assert modality("ISO 27001 certification is desirable.") == "preferred"
    assert modality("The contract period is three years.") == "unknown"


def test_category_from_section_first():
    assert categorize(["Annexure 02 - Evaluation Terms", "A. Eligibility Criteria Compliance"], "Copy of certificate") == "eligibility"
    assert categorize(["3. Terms and conditions", "3.9 Liquidated Damages"], "The bidder shall pay 0.5% per week") == "legal"
    assert categorize([], "The bidder shall furnish an EMD of Rs 1 crore") == "emd"
    assert categorize(["Annexure 12 - Project Scope", "1. Functional Requirement", "1.2.1 Setting up the Platform"], "x") == "technical"
    assert categorize(["2. Evaluation process", "Table A - Technical and Functional Compliance Criteria"], "Does it support?") == "technical"


def cdr(blocks, tables=(), no_text=()):
    return {"document_version_id": VID,
            "pages": [{"page": p, "text_source": "none" if p in no_text else "native", "quality": {"score": 1.0, "flags": []}} for p in (1, 2)],
            "blocks": [{"block_id": f"b{i}", "type": t, "page": p, "bbox": [72, 100 + i, 500, 120 + i], "text": x, "section_path": sp}
                       for i, (t, p, x, sp) in enumerate(blocks)],
            "tables": list(tables)}


def cells(rows, page=1):
    out = []
    for r, (sn, text) in enumerate(rows):
        out += [{"row": r, "col": 0, "text": sn, "page": page, "bbox": [40, 100 + 20 * r, 60, 115 + 20 * r]},
                {"row": r, "col": 1, "text": text, "page": page, "bbox": [70, 100 + 20 * r, 500, 115 + 20 * r]}]
    return out


def test_obligation_sentences_with_verified_quotes_and_duplicates_dropped():
    body = "The bidder shall submit the bid before the deadline. The office is in Mumbai. Bidders should attach an ISO certificate."
    doc = cdr([("paragraph", 1, body, ["1. Introduction", "1.3 Submission"]),
               ("paragraph", 1, "The bidder shall submit the bid before the deadline.", ["1. Introduction"])])
    items, st = extract(doc, {1: body}, TID)
    assert [(i["modality"], i["text"]) for i in items] == [("mandatory", "The bidder shall submit the bid before the deadline."),
                                                           ("preferred", "Bidders should attach an ISO certificate.")]
    assert st["dropped_duplicate"] == 1 and all(i["needs_review"] and i["sources"][0]["verification"] == "verbatim" for i in items)
    assert items[0]["subcategory"] == "1. Introduction > 1.3 Submission" and items[0]["category"] == "submission"


def test_unverified_quote_is_dropped_unless_found_in_its_own_box():
    doc = cdr([("paragraph", 1, "The bidder must hold a valid GST registration.", [])])
    items, st = extract(doc, {1: "unrelated page text"}, TID)
    assert items == [] and st["dropped_unverified"] == 1
    items, st = extract(doc, {1: "unrelated page text"}, TID, region_text=lambda p, b: "The bidder must hold a valid GST registration.")
    assert len(items) == 1 and st["verified_in_box"] == 1


def test_numbered_compliance_rows_kept_but_label_rows_skipped():
    rows = [("1", "Does the solution support explicit consent capture?"), ("2", "Can Data Principals withdraw consent at any time?"),
            ("3", "Does it provide APIs for integration with audit systems?"), ("4", "Does it support high availability?"),
            ("5", "RFP Issuance Date")]
    table = {"table_id": "t1", "pages": [1], "cells": cells(rows), "section_path": ["Table A - Technical and Functional Compliance Criteria"]}
    text = " ".join(t for _, t in rows)
    items, st = extract(cdr([], [table]), {1: text}, TID)
    assert [i["text"] for i in items] == [t for _, t in rows[:4]] and st["skipped_label_rows"] == 1
    assert all(i["category"] == "technical" and i["sources"][0]["table_id"] == "t1" for i in items)


def test_sentences_are_not_cut_after_abbreviations():
    body = "The bidder shall have a turnover of Rs. 50 crore, i.e. Rs. 5,000 lakh. Sr. No. 4 shall be signed by the CEO."
    items, _ = extract(cdr([("paragraph", 1, body, [])]), {1: body}, TID)
    assert [i["text"] for i in items] == ["The bidder shall have a turnover of Rs. 50 crore, i.e. Rs. 5,000 lakh.",
                                          "Sr. No. 4 shall be signed by the CEO."]


def test_rejection_risk_only_when_the_text_says_so():
    body = "Bids without the EMD shall be summarily rejected. The bidder shall submit three copies of the bid."
    items, _ = extract(cdr([("paragraph", 1, body, [])]), {1: body}, TID)
    assert [(i["text"][:20], i["disqualifying"]) for i in items] == [("Bids without the EMD", True), ("The bidder shall sub", False)]


def test_question_and_answer_tables_are_not_requirements():
    rows = [("S No", "Clarification point as stated in the tender document")] + [
        (str(n), f"Sec 2.{n} item {n}: please confirm whether the platform must support feature number {n}") for n in range(1, 7)]
    table = {"table_id": "q1", "pages": [1], "cells": cells(rows), "section_path": ["Pre-bid clarifications"]}   # row 0 is the header
    items, st = extract(cdr([], [table]), {1: " ".join(t for _, t in rows)}, TID)
    assert items == [] and st["skipped_qa_tables"] == 1


def test_pages_without_text_layer_yield_nothing():
    doc = cdr([("paragraph", 2, "The bidder shall submit the EMD.", [])], no_text=(2,))
    assert extract(doc, {2: "The bidder shall submit the EMD."}, TID)[0] == []
