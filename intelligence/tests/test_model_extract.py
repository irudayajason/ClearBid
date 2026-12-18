"""Model requirement pass (aiengine.windows, aiengine.extract; P4-01, D-005), with a fake model: no GPU needed."""
from aiengine.extract import extract, merge, run_windows, validate
from aiengine.llm import GenStats
from aiengine.windows import render, units, windows
from docintel.obligations import extract as rules

VID = "33333333-3333-4333-8333-333333333333"
TID = "22222222-2222-4222-8222-222222222222"
RUN = "44444444-4444-4444-8444-444444444444"

P1 = ("The bidder shall have an average annual turnover of Rs. 50 crore in the last 3 financial years. "
      "The Bank will evaluate bids in two stages.")
P2 = "Bidders should hold ISO 27001 certification."


def doc():
    return {"document_version_id": VID,
            "pages": [{"page": p, "text_source": "native", "quality": {"score": 1.0, "flags": []}} for p in (1, 2)],
            "blocks": [{"block_id": "h1", "type": "heading", "page": 1, "bbox": [72, 60, 500, 80], "text": "2. Eligibility Criteria",
                        "section_path": ["2. Eligibility Criteria"]},
                       {"block_id": "b1", "type": "paragraph", "page": 1, "bbox": [72, 100, 500, 140], "text": P1,
                        "section_path": ["2. Eligibility Criteria"]},
                       {"block_id": "b2", "type": "paragraph", "page": 2, "bbox": [72, 100, 500, 120], "text": P2,
                        "section_path": ["2. Eligibility Criteria"]},
                       {"block_id": "f1", "type": "figure", "page": 2, "bbox": [72, 300, 500, 400], "text": "logo", "section_path": []}],
            "tables": [{"table_id": "t1", "pages": [2], "section_path": ["2. Eligibility Criteria"], "cells": [
                {"row": 0, "col": 0, "page": 2, "bbox": [40, 200, 60, 215], "text": "1"},
                {"row": 0, "col": 1, "page": 2, "bbox": [70, 200, 300, 215], "text": "Bidder must not be blacklisted"},
                {"row": 0, "col": 2, "page": 2, "bbox": [310, 200, 500, 215], "text": "Self declaration"}]}]}


PAGES = {1: "2. Eligibility Criteria\n" + P1, 2: P2 + "\n1 Bidder must not be blacklisted Self declaration"}


class FakeLLM:
    def __init__(self, answers):
        self.answers, self.calls = answers, 0

    def generate_json(self, system, prompt, schema, options=None):
        self.calls += 1
        return {"requirements": self.answers}, GenStats("fake", valid_json=True, wall_s=0.5)


def item(unit, quote, category="eligibility", modality="mandatory", **kw):
    return {"unit": unit, "quote": quote, "category": category, "modality": modality, "disqualifying": False, "proof_required": [], **kw}


def test_units_follow_reading_order_and_windows_cover_every_unit():
    us = units(doc())
    assert [u.uid for u in us] == ["u00000", "u00001", "u00002", "u00003"]          # figure skipped
    assert us[3].table_id == "t1" and us[3].text == "1 | Bidder must not be blacklisted | Self declaration"
    long = [type(us[0])(f"x{i}", 1, i, "word " * 300, [f"S{i // 5}"], None) for i in range(30)]
    ws = windows(long, size=6000)
    assert {u.uid for w in ws for u in w} == {u.uid for u in long}
    assert all(sum(len(u.text) for u in w) <= 6000 + 1500 for w in ws)
    assert "## Section: 2. Eligibility Criteria" in render(windows(us)[0]) and "[u00003] (p. 2, table row)" in render(windows(us)[0])


def test_invented_quotes_wrong_units_and_bad_numbers_are_caught():
    us = units(doc())
    ws = windows(us)
    raw = run_windows(FakeLLM([
        item("u00001", "The bidder shall have an average annual turnover of Rs. 50 crore in the last 3 financial years.",
             threshold={"operator": "gte", "value": 50, "unit": "crore"}),
        item("u00001", "Bidders should hold ISO 27001 certification.", modality="mandatory"),         # wrong unit, right window
        item("u00002", "The bidder shall have ten years of banking experience.", category="eligibility"),  # invented
        item("u00003", "Bidder must not be blacklisted | Self declaration", proof_required=["Self declaration"],
             threshold={"operator": "gte", "value": 5}),                                                  # number not in quote
        item("u09999", "Bidder must not be blacklisted"),                                                 # unknown unit, dup
    ]), ws)
    ok, st = validate(raw, ws, PAGES)
    assert [i["quote"] for i in ok] == [
        "The bidder shall have an average annual turnover of Rs. 50 crore in the last 3 financial years.",
        "Bidders should hold ISO 27001 certification.", "Bidder must not be blacklisted | Self declaration",
        "Bidder must not be blacklisted"]                                              # overlap is resolved by merge()
    assert ok[1]["unit"].uid == "u00002" and ok[1]["modality"] == "preferred"       # the words decide, not the model
    assert ok[3]["unit"].uid == "u00003"                                            # unknown unit id, found in the window
    assert ok[0]["normalized"]["value"] == 50 and ok[2]["normalized"] is None
    assert st["unit_corrected"] == 1 and st["quote_not_in_window"] == 1 and st["threshold_dropped"] == 1 and st["bad_unit"] == 1


def test_merge_confirms_rule_items_and_adds_model_only_items():
    d = doc()
    rule_items, _ = rules(d, PAGES, TID, RUN)
    ws = windows(units(d))
    llm = FakeLLM([item("u00001", "average annual turnover of Rs. 50 crore in the last 3 financial years", category="eligibility",
                        threshold={"operator": "gte", "value": 50, "unit": "crore"}, proof_required=["Audited balance sheets"]),
                   item("u00003", "Bidder must not be blacklisted", proof_required=["Self declaration"], disqualifying=True)])   # no rejection words
    items, st = extract(llm, d, PAGES, TID, RUN, ws, rule_items)
    by_text = {i["text"]: i for i in items}
    turnover = by_text["The bidder shall have an average annual turnover of Rs. 50 crore in the last 3 financial years."]
    assert turnover["found_by"] == ["rules", "model"] and turnover["normalized"]["value"] == 50
    assert turnover["proof_required"] == ["Audited balance sheets"] and turnover["confidence"] > 0.9
    black = by_text["Bidder must not be blacklisted"]
    assert black["found_by"] == ["model"] and not black["disqualifying"] and black["sources"][0]["table_id"] == "t1"
    assert by_text["Bidders should hold ISO 27001 certification."]["found_by"] == ["rules"]
    assert st["confirmed_rule_items"] == 1 and st["model_only"] == 1 and st["windows"] == 1
    assert [i["order_key"][:4] for i in items] == ["0001", "0002", "0002"] and all(i["needs_review"] for i in items)


def test_resume_skips_windows_already_answered_and_failures_are_counted():
    ws = windows(units(doc()))
    llm = FakeLLM([])
    done = run_windows(llm, ws, done={"0": {"items": [], "stats": {"valid_json": True, "wall_s": 1.0}}})
    assert llm.calls == 0 and list(done) == ["0"]

    class Broken:
        def generate_json(self, *a, **k):
            raise TimeoutError("runtime gone")
    raw = run_windows(Broken(), ws)
    _, st = validate(raw, ws, PAGES)
    assert st["failed_windows"] == 1


def test_merge_never_doubles_overlapping_model_quotes():
    d = doc()
    ws = windows(units(d))
    acc, _ = validate(run_windows(FakeLLM([item("u00003", "Bidder must not be blacklisted | Self declaration")]), ws), ws, PAGES)
    acc2, _ = validate(run_windows(FakeLLM([item("u00003", "Bidder must not be blacklisted")]), ws), ws, PAGES)
    items, st = merge([], acc + acc2, TID, VID, RUN)
    assert len(items) == 1 and st["model_only"] == 1


def test_question_and_answer_tables_are_not_sent_to_the_model():
    d = doc()
    d["tables"].append({"table_id": "q1", "pages": [2], "section_path": [], "cells": [
        {"row": 0, "col": 0, "page": 2, "bbox": [40, 500, 300, 515], "text": "Clarification point as stated in the tender", "is_header": True},
        {"row": 1, "col": 0, "page": 2, "bbox": [40, 520, 300, 535], "text": "Please confirm the bidder must host on premises"}]})
    assert all(u.table_id != "q1" for u in units(d))


def test_a_cut_off_answer_is_asked_again_in_halves():
    """A window whose answer hits the output limit is invalid JSON; its halves are asked instead (KI-31)."""
    us = units(doc())

    class Truncating:
        calls = []

        def generate_json(self, system, prompt, schema, options=None):
            n = prompt.count("[u0")
            Truncating.calls.append(n)
            if n > 2:                                                   # too much to answer in one go
                return None, GenStats("fake", valid_json=False, wall_s=1.0, output_tokens=3072)
            items = [item("u00001", "The bidder shall have an average annual turnover of Rs. 50 crore in the last 3 financial years.")] \
                if "u00001" in prompt else []
            return {"requirements": items}, GenStats("fake", valid_json=True, wall_s=1.0, output_tokens=100)

    raw = run_windows(Truncating(), windows(us))
    ok, st = validate(raw, windows(us), PAGES)
    assert Truncating.calls == [4, 2, 2] and st["split_windows"] == 1 and st["invalid_json_windows"] == 0
    assert [i["quote"][:22] for i in ok] == ["The bidder shall have "]
