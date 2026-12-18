"""P6a (decision D-011, FR-27): eligibility checks are exact and say "data not found" when the company has no record."""
from datetime import date

from tip_api.eligibility import amounts, assess, assess_one

REF = date(2026, 3, 15)


def req(text, **kw):
    return {"id": kw.pop("id", "r1"), "text": text, "category": "eligibility", "modality": kw.pop("modality", "mandatory"),
            "disqualifying": True, "normalized": kw.pop("normalized", None), "review_status": kw.pop("review_status", "pending"),
            "reviewed_value": kw.pop("reviewed_value", None), "document_version_id": None, "page": 77, **kw}


def ev(kind, title="x", valid_to=None, **fact):
    return {"id": f"{kind}-{title}-{fact.get('period') or fact.get('date') or ''}", "kind": kind, "title": title, "fact": fact,
            "valid_to": valid_to, "is_active": True}


TURNOVER = "The bidder must have average annual turnover of Rs. 12 Crore (MSE / Start-ups – Rs. 7.50 Crores) in the last three financial years"
YEARS = [ev("turnover", period="FY 2022-23", amount=70_000_000), ev("turnover", period="FY 2023-24", amount=80_000_000),
         ev("turnover", period="FY 2024-25", amount=90_000_000), ev("turnover", period="FY 2019-20", amount=500_000_000)]


def test_money_in_indian_units():
    assert amounts("Rs. 12 Crore and Rs 7.50 Crores, INR 50 lakh, ₹ 10,00,000/-, 3 years") == [120_000_000, 75_000_000, 5_000_000, 1_000_000]


def test_turnover_average_of_the_last_three_years_with_and_without_mse_relaxation():
    r = assess_one(req(TURNOVER), YEARS, REF)
    assert r["status"] == "not_met" and r["company_value"].startswith("Rs. 8 crore (average of 3")      # the old year is ignored
    mse = YEARS + [ev("registration", "Udyam registration (MSE)")]
    r = assess_one(req(TURNOVER), mse, REF)
    assert r["status"] == "met" and "relaxation" in r["threshold"]
    assert assess_one(req(TURNOVER), YEARS[:2], REF)["status"] == "data_not_found"                    # two of three years recorded
    assert assess_one(req(TURNOVER), [], REF)["status"] == "data_not_found"
    each = "Turnover of at least Rs. 7 crore in each of the last three financial years"
    assert assess_one(req(each), YEARS, REF)["status"] == "met"
    assert assess_one(req("Turnover of at least Rs. 7.5 crore in each of the last three financial years"), YEARS, REF)["status"] == "not_met"


def test_a_corrected_value_replaces_the_extracted_threshold():
    r = req(TURNOVER, review_status="corrected", reviewed_value={"value": 5, "unit": "INR crore"})
    assert assess_one(r, YEARS, REF)["status"] == "met"


def test_age_is_counted_in_full_years_on_the_reference_date():
    t = "The bidder should be in existence in India for at least 5 years as on the date of bid submission"
    assert assess_one(req(t), [ev("incorporation", date="2021-03-15")], REF)["status"] == "met"           # exactly five years
    assert assess_one(req(t), [ev("incorporation", date="2021-03-16")], REF)["status"] == "not_met"       # one day short
    assert assess_one(req(t), [], REF)["status"] == "data_not_found"


def test_certificates_expired_or_missing():
    t = "The bidder must hold valid ISO 27001 and ISO 9001 certificates"
    good = [ev("certification", "ISO/IEC 27001:2022", valid_to=date(2027, 1, 1)), ev("certification", "ISO 9001:2015", valid_to=None)]
    assert assess_one(req(t), good, REF)["status"] == "met"
    old = [ev("certification", "ISO/IEC 27001:2022", valid_to=date(2026, 1, 1)), good[1]]
    assert assess_one(req(t), old, REF)["status"] == "not_met"
    assert assess_one(req(t), good[1:], REF)["status"] == "data_not_found"


def test_orders_absent_give_data_not_found_and_enough_orders_still_need_a_person():
    t = "The bidder should have executed at least 2 (two) similar orders of value Rs. 1 crore each in the last 5 years"
    assert assess_one(req(t), [], REF)["status"] == "data_not_found"
    pos = [ev("purchase_order", "Bank A", amount=15_000_000, date="2024-05-01"), ev("purchase_order", "Bank B", amount=12_000_000, date="2022-01-10"),
           ev("purchase_order", "Bank C", amount=50_000_000, date="2019-01-10")]                                # too old
    assert assess_one(req(t), pos, REF)["status"] == "needs_review"
    assert assess_one(req(t), pos[:1] + pos[2:], REF)["status"] == "not_met"


def test_net_worth_staff_and_no_rule():
    assert assess_one(req("The bidder should have a positive net worth in the last financial year"),
                      [ev("net_worth", period="FY 2024-25", amount=1)], REF)["status"] == "met"
    assert assess_one(req("At least 50 full-time employees on its payroll"), [ev("employee_count", count=49)], REF)["status"] == "not_met"
    assert assess_one(req("The bidder should not be blacklisted by any government body"), [], REF)["status"] == "needs_review"


def test_assess_skips_rejected_and_duplicates_and_sorts_failures_first():
    items = [req(TURNOVER, id="a"), req(TURNOVER, id="b"), req("Positive net worth", id="c", review_status="rejected"),
             req("The bidder should not be blacklisted", id="d")]
    out = assess(items, YEARS, REF)
    assert [i["requirement_id"] for i in out["items"]] == ["a", "d"] and out["counts"]["not_met"] == 1
