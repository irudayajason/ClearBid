import csv
import sys
from pathlib import Path

import pytest

from aiengine.validate import check_numbers, check_quote, confidence, gem_metadata

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "eval"))
from harness.metrics import load_gold, prf, recall_at_k  # noqa: E402

PAGE = "The bidder should have average annual turnover of Rs. 12 Crore (MSE / Start-ups – Rs. 7.50 Crores)."


def test_quote_levels():
    assert check_quote("average annual turnover of Rs. 12 Crore", PAGE) == "verbatim"
    assert check_quote("average  annual\nturnover of RS. 12 crore", PAGE) == "normalized"
    assert check_quote("average annual turnover of Rs. 21 Crore", PAGE) == "unverified"
    assert check_quote("average annual turnover of Rs. 12 Crore (MSE / Start-ups - Rs. 7.5O Crores)", PAGE, ocr_page=True) == "ocr_fuzzy"
    assert check_quote("average annual turnover of Rs. 12 Crore (MSE / Start-ups - Rs. 7.5O Crores)", PAGE) == "unverified"


def test_numbers_must_come_from_quote():
    assert check_numbers([12, "7.50"], PAGE)
    assert check_numbers([7.5], PAGE)
    assert not check_numbers([2000], "Engine capacity 200 CC")      # the 200 vs 2000 CC case


def test_confidence_is_computed():
    assert confidence("unverified", 1.0, None) == 0.0
    assert confidence("unverified", 1.0, True) == 0.0          # agreeing numbers cannot rescue a missing quote
    assert confidence("verbatim", 1.0, True) > confidence("ocr_fuzzy", 0.6, None)


def test_gem_fallback_marks_missing_not_stated():
    m = gem_metadata("Bid Number: GEM/2025/B/9532432 Bid End Date/Time 20-10-2025 15:00:00")
    assert m["bid_number"] == "GEM/2025/B/9532432" and m["bid_end"] == "20-10-2025 15:00:00"
    assert m["emd_amount"] == "not_stated"


def test_prf_and_mandatory_recall():
    gold = [{"doc_id": "D", "page": "1", "quote": "shall submit EMD of Rs 5 lakh", "modality": "mandatory"},
            {"doc_id": "D", "page": "2", "quote": "ISO 27001 certificate is desirable", "modality": "preferred"}]
    pred = [{"doc_id": "D", "page": "1", "quote": "submit EMD of Rs 5 lakh"}, {"doc_id": "D", "page": "3", "quote": "noise"}]
    m = prf(pred, gold)
    assert (m["tp"], m["precision"], m["recall"], m["mandatory_recall"]) == (1, 0.5, 0.5, 1.0)
    assert recall_at_k([["a", "b"], ["c"]], [{"b"}, {"z"}], k=10) == 0.5


def test_gold_without_labeller_is_refused(tmp_path):
    p = tmp_path / "requirements.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["label_id", "doc_id", "page", "quote", "labeller"])
        w.writeheader()
        w.writerow({"label_id": "L1", "doc_id": "D", "page": "1", "quote": "x", "labeller": ""})
    with pytest.raises(ValueError):
        load_gold(p)
