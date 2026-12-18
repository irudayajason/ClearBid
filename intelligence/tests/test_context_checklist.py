"""P4-03 (D-007): lead-ins, running lines and buyer terms in the rules and the model pass; the answer cache; the bid
checklist. Synthetic documents only (no tender text)."""
from aiengine.extract import AnswerCache, answer_key, merge, run_windows, validate
from aiengine.llm import GenStats
from aiengine.windows import units, windows
from docintel import checklist, context
from docintel.obligations import extract as rules

VID = "33333333-3333-4333-8333-333333333333"
TID = "22222222-2222-4222-8222-222222222222"
RUN = "44444444-4444-4444-8444-444444444444"
SEC = ["8. Scope of Work", "8.1 Deliverables"]
HEADER = "RFP for Selection of Vendor for a Privacy Platform"


def doc(blocks, tables=(), pages=6):
    return {"document_version_id": VID,
            "pages": [{"page": p, "text_source": "native", "quality": {"score": 1.0, "flags": []}} for p in range(1, pages + 1)],
            "blocks": [{"block_id": f"b{i}", "type": t, "page": p, "bbox": [72, top, 500, top + 15], "text": x, "section_path": sp}
                       for i, (t, p, top, x, sp) in enumerate(blocks)],
            "tables": list(tables)}


def page_text(d):
    out = {}
    for b in d["blocks"]:
        out[b["page"]] = out.get(b["page"], "") + b["text"] + "\n"
    for t in d["tables"]:
        for c in t["cells"]:
            out[c["page"]] = out.get(c["page"], "") + c["text"] + "\n"
    return out


def deliverables():
    blocks = [("heading", 1, 60, "8.1 Deliverables", SEC),
              ("paragraph", 1, 100, "The bidder shall deliver, at a minimum:", SEC),
              ("list_item", 1, 120, "Approved Project Management Plan.", SEC),
              ("list_item", 1, 140, "Meeting briefings, presentations, and MOMs.", SEC),
              ("paragraph", 1, 170, "The Bank shall have the right to cancel the tender at any stage.", SEC),
              ("paragraph", 1, 190, "The Bank reserves the right to inspect, and the bidder shall give access to its premises.", SEC)]
    blocks += [("paragraph", p, 20, HEADER, []) for p in range(1, 7)]
    return doc(blocks)


def test_running_header_is_found_and_never_a_requirement():
    d = deliverables()
    assert context.line_key(HEADER) in context.running_lines(d)
    items, st = rules(d, page_text(d), TID)
    assert st["skipped_running_lines"] == 6 and not any(HEADER in i["text"] for i in items)


def test_list_items_carry_their_lead_in_and_the_lead_in_is_not_listed_alone():
    d = deliverables()
    items, st = rules(d, page_text(d), TID)
    texts = [i["text"] for i in items]
    assert "The bidder shall deliver, at a minimum: Approved Project Management Plan." in texts
    assert "The bidder shall deliver, at a minimum:" not in texts
    plan = next(i for i in items if i["text"].endswith("Management Plan."))
    assert plan["modality"] == "mandatory" and len(plan["sources"]) == 2
    assert [s["quote"] for s in plan["sources"]] == ["Approved Project Management Plan.", "The bidder shall deliver, at a minimum:"]
    assert st["list_items_from_lead_in"] == 2


def test_buyer_terms_are_informational_unless_the_bidder_also_has_a_duty():
    d = deliverables()
    items, _ = rules(d, page_text(d), TID)
    by = {i["text"]: i["modality"] for i in items}
    assert by["The Bank shall have the right to cancel the tender at any stage."] == "informational"
    assert by["The Bank reserves the right to inspect, and the bidder shall give access to its premises."] == "mandatory"
    assert context.buyer_term("All letters must be addressed to the following:")
    assert context.buyer_term("If the Bank undergoes a merger, this RFP shall continue.")
    assert context.buyer_term("The decision of the Bank shall be final and binding on all the vendors.")
    assert not context.buyer_term("All observations shall be addressed to ensure compliance.")
    assert not context.buyer_term("Respondents should provide their email address for replies.")
    assert not context.buyer_term("The bidder shall submit an EMD of Rs. 1 crore.")


class FakeLLM:
    model = "fake-model"

    def __init__(self, answers):
        self.answers, self.calls = answers, 0

    def generate_json(self, system, prompt, schema, options=None):
        self.calls += 1
        return {"requirements": self.answers}, GenStats("fake", valid_json=True, wall_s=0.5)


def test_model_items_get_lead_ins_honest_modality_and_lose_headings_and_introductions():
    d = deliverables()
    us = units(d)
    uid = {u.text: u.uid for u in us}
    ans = [{"unit": uid["8.1 Deliverables"], "quote": "8.1 Deliverables", "category": "scope", "modality": "mandatory"},
           {"unit": uid["The bidder shall deliver, at a minimum:"], "quote": "The bidder shall deliver, at a minimum:", "category": "scope",
            "modality": "mandatory"},
           {"unit": uid["Meeting briefings, presentations, and MOMs."], "quote": "Meeting briefings, presentations, and MOMs.",
            "category": "scope", "modality": "preferred"},
           {"unit": uid[HEADER], "quote": HEADER, "category": "other", "modality": "mandatory"}]
    for a in ans:
        a.update(disqualifying=False, proof_required=[])
    wins = windows(us)
    raw = run_windows(FakeLLM(ans), wins[:1])
    acc, st = validate(raw, wins, page_text(d))
    assert st["heading"] == 1 and st["introduction_only"] == 1 and st["running_line"] == 1
    assert len(acc) == 1 and acc[0]["lead"]["text"] == "The bidder shall deliver, at a minimum:"
    assert acc[0]["modality"] == "mandatory"                  # from the lead-in's words, not the model's "preferred"
    merged, _ = merge([], acc, TID, VID, RUN)
    assert merged[0]["text"] == "The bidder shall deliver, at a minimum: Meeting briefings, presentations, and MOMs."
    assert len(merged[0]["sources"]) == 2


def test_the_model_alone_never_makes_an_item_mandatory():
    d = doc([("paragraph", 1, 100, "Real-time integration health dashboard with alerts for failures.", ["2.2 Monitoring"])])
    us = units(d)
    ans = [{"unit": us[0].uid, "quote": us[0].text, "category": "technical", "modality": "mandatory", "disqualifying": False, "proof_required": []}]
    acc, st = validate(run_windows(FakeLLM(ans), windows(us)), windows(us), page_text(d))
    assert acc[0]["modality"] == "unknown" and st["model_mandatory_not_used"] == 1


def test_answers_are_cached_by_model_and_window(tmp_path):
    d = deliverables()
    wins = windows(units(d))
    cache = AnswerCache(tmp_path)
    llm = FakeLLM([])
    run_windows(llm, wins, cache=cache)
    again = run_windows(llm, wins, cache=cache)
    assert llm.calls == len(wins) and all(a["stats"].get("cached") for a in again.values())
    other = windows(units(doc([("paragraph", 1, 100, "Something else entirely, longer than before.", [])])))
    assert answer_key("fake-model", wins[0]) != answer_key("fake-model", other[0])
    assert answer_key("fake-model", wins[0]) != answer_key("other-model", wins[0])


def table(tid, rows, page=3, section=("Annexure 01 - Guidelines for submission details",)):
    cells = []
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            if text is not None:
                cells.append({"row": r, "col": c, "text": text, "page": page, "bbox": [40 + 150 * c, 200 + 20 * r, 180 + 150 * c, 215 + 20 * r],
                              "is_header": r == 0})
    return {"table_id": tid, "pages": [page], "section_path": list(section), "cells": cells}


def test_checklist_reads_the_submission_table_under_its_lead_in():
    sub = table("t-sub", [["Section#", "Section Heading", "Performa Given"],
                          ["1.", "Covering letter", "Bidder to provide"],
                          ["2.", "Eligibility criteria compliance", "Annexure 02"],
                          ["3.", "Bid Security (EMD): � Transaction details (Annexure 04) OR � Bank Guarantee", "Annexure 04 / 05"],
                          ["4.", "Integrity pact", "Annexure 20"]])
    d = doc([("paragraph", 3, 150, "Eligibility and Technical Bid must contain the following:", list(sub["section_path"]))], [sub])
    pt = page_text(d)
    pt[3] = pt[3].replace("�", "•")                     # the PDF has real bullets; the parse has a broken glyph
    items, st = checklist.extract(d, pt, TID)
    assert [(i["serial"], i["form_ref"]) for i in items] == [("1", "Bidder to provide"), ("2", "Annexure 02"), ("3", "Annexure 04 / 05"),
                                                            ("4", "Annexure 20")]
    emd = items[2]
    assert emd["name"].startswith("Bid Security (EMD):") and "�" not in emd["name"]
    assert all(s["quote"] in pt[3] for s in emd["sources"])        # every quote is on the page as it stands
    assert all(i["status"] == "pending" and i["owner"] is None and i["group"] == "bid_documents" for i in items)


def test_checklist_takes_one_proof_per_eligibility_criterion_with_group_numbers():
    elig = table("t-elig", [["S No", "Eligibility Criteria", "Complied (Yes/No)", "Supporting Required"],
                            ["A", "General", None, None],
                            ["1", "Bidder must be a registered company", None, "Certificate of Incorporation"],
                            ["2", "Bidder must not be blacklisted", None, "Self-certified letter"],
                            ["B", "Financial", None, None],
                            ["1", "Average annual turnover of Rs. 12 crore", None, "Audited financial statements"],
                            [None, "in the last three years", None, "and CA certificate"]],
                 section=("Annexure 02 - Evaluation Terms", "A. Eligibility Criteria Compliance"))
    d = doc([], [elig])
    items, st = checklist.extract(d, page_text(d), TID)
    assert [(i["serial"], i["name"]) for i in items] == [("A1", "Certificate of Incorporation"), ("A2", "Self-certified letter"),
                                                        ("B1", "Audited financial statements and CA certificate")]
    assert items[2]["for_requirement"] == "Average annual turnover of Rs. 12 crore in the last three years"
    assert all(i["group"] == "eligibility_proof" for i in items)


def test_checklist_money_comes_from_gem_fields_and_other_tables_are_ignored():
    plain = table("t-x", [["Sr", "Item", "Qty"], ["1", "Licence", "10"], ["2", "Support", "1"], ["3", "Training", "2"]],
                  section=("Bill of material",))
    d = doc([], [plain])
    src = {"document_version_id": VID, "page": 1, "bbox": None, "block_id": "g1", "table_id": None, "row": None,
           "quote": "EMD Amount 10000000", "verification": "verbatim", "source_url": None}
    gem = [{"attribute": "gem.emd_amount", "text": "EMD amount: 10000000", "normalized": {"value": 10000000}, "modality": "mandatory",
            "sources": [src]},
           {"attribute": "gem.epbg_percent", "text": "ePBG percentage: not stated in the document", "normalized": None,
            "modality": "not_stated", "sources": []}]
    items, st = checklist.extract(d, page_text(d), TID, gem_items=gem)
    assert [(i["group"], i["name"]) for i in items] == [("money", "Earnest money deposit (EMD)")] and st["tables_used"] == 0
