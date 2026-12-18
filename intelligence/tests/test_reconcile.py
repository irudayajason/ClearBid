"""Conflicts between the documents of one tender (docintel.reconcile; P4-02, D-006). Deterministic, no model."""
from datetime import datetime

from aiengine.windows import Unit
from docintel.reconcile import inr, reconcile, when

TID = "22222222-2222-4222-8222-222222222222"
RFP = "55555555-5555-4555-8555-555555555555"
GEM_SRC = {"document_version_id": "66666666-6666-4666-8666-666666666666", "page": 1, "bbox": [1, 1, 2, 2], "block_id": None,
           "table_id": None, "row": None, "quote": "x", "verification": "verbatim", "source_url": None}


def gem(attr, value, unit=None):
    return {"attribute": f"gem.{attr}", "normalized": {"operator": "eq", "value": value, "unit": unit}, "sources": [GEM_SRC]}


def row(i, text, page=2):
    return Unit(f"u{i:05d}", page, 100 + i, text, [], [40, 100 + i, 500, 120 + i], table_id="t1", row=i,
                cells=[{"page": page, "bbox": [40, 100 + i, 500, 120 + i], "text": p} for p in text.split(" | ")])


def para(i, text, page=77):
    return Unit(f"u{i:05d}", page, 100 + i, text, [], [40, 100 + i, 500, 140 + i], block_id=f"b{i}")


def run(gem_items, units):
    texts = {}
    for u in units:
        texts[u.page] = texts.get(u.page, "") + "\n" + u.text.replace(" | ", " ")
    return reconcile(gem_items, [(RFP, units, texts, None)], TID)


def test_mse_relaxation_conflict_shows_both_sources_and_agreements_are_counted():
    us = [para(1, "The Bidder must have registered average annual turnover of Rs. 12 Crore (MSE / Start-ups - Rs. 7.50 Crores) "
                  "during the last three completed financial years."),
          row(2, "4 | Last Date of Submission of RFP Response (Closing Date) | 20th July 2026 at 03:00 P.M."),
          row(3, "7 | Bid Security (Earnest Money Deposit) | Rs. 1 Crore (Rupees One Crore only).")]
    items = [gem("min_avg_turnover", 1200, "INR lakh"), gem("mse_relaxation", "No"), gem("emd_amount", 10000000, "INR"),
             gem("bid_end", "2026-07-20T15:00:00", "IST")]
    conflicts, checks = run(items, us)
    assert [c["attribute"] for c in conflicts] == ["gem.mse_relaxation"]
    c = conflicts[0]
    assert c["severity"] == "critical" and c["status"] == "open"
    assert [v["value"] for v in c["values"]] == ["No (GeM bid)", "Yes: MSE / Start-ups - Rs. 7.50 Crores"]
    assert c["values"][1]["source"]["page"] == 77 and c["values"][1]["source"]["verification"] != "unverified"
    by = {k["attribute"]: k for k in checks}
    assert by["min_avg_turnover"]["agree"] == 1 and by["emd_amount"]["agree"] == 1 and by["bid_end"]["agree"] == 1


def test_differing_values_conflict_and_unverifiable_statements_are_never_used():
    us = [para(1, "The bidder must have an average annual turnover of Rs. 50 Crore in the last three financial years.")]
    conflicts, _ = run([gem("min_avg_turnover", 1200, "INR lakh")], us)
    assert [v["value"] for v in conflicts[0]["values"]] == ["₹12 crore (GeM bid)", "₹50 crore"]
    conflicts, checks = reconcile([gem("min_avg_turnover", 1200, "INR lakh")], [(RFP, us, {77: "unrelated"}, None)], TID)
    assert conflicts == [] and checks[0]["found"] == 0


def test_emd_exemption_and_refund_sentences_are_not_amounts():
    us = [para(1, "Exemption from submission of EMD shall be given to bidders who are MSE."),
          para(2, "Earnest money of unsuccessful bidders shall be returned within 15 days after the award of contract.")]
    conflicts, checks = run([gem("emd_amount", 10000000, "INR")], us)
    assert conflicts == [] and checks[0]["found"] == 0


def test_dates_and_money_are_read_the_indian_way():
    assert when("20th July 2026 at 03:00 P.M.") == datetime(2026, 7, 20, 15, 0)
    assert when("on 20.07.2026 at 15:30") == datetime(2026, 7, 20, 15, 30)
    assert [inr(1e7), inr(7.5e7), inr(5e6), inr(5000)] == ["₹1 crore", "₹7.5 crore", "₹50 lakh", "₹5,000"]
