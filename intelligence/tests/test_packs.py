"""P7 (decision D-014, FR-45): pack settings change behaviour for one job and are restored after; a regression case
built from a correction passes or fails by pack, so a rollback restores the previous behaviour on a fixed fixture."""
from aiengine import pack
from aiengine.validate import check_numbers
from docintel import regression
from docintel.obligations import extract as rules
from test_context_checklist import TID, doc, page_text, table

ROWS = [["Sr", "Feature"], ["1", "Consent ledger with tamper evidence"], ["2", "Data principal rights portal for requests"],
        ["3", "Breach notification workflow within seventy two hours"], ["4", "Cookie banner manager"], ["5", "Audit trail export to SIEM tools"]]


def fixture():
    t = table("t-feat", ROWS, page=4, section=("Table A - Functional requirements",))
    d = doc([("paragraph", 4, 120, "Table A - Functional requirements", [])], [t])
    return d, page_text(d)


CASE = {"case_id": "c1", "document_version_id": "v", "page": 4, "quote": "Cookie banner manager", "expected": {"present": True}}


def items_with(settings):
    d, pt = fixture()
    with pack.applied(settings):
        return rules(d, pt, TID)[0]


def test_settings_apply_for_one_job_and_are_restored():
    assert pack.get("table_row_min_words") == 8 and check_numbers([3], "three years")
    with pack.applied({"number_words": False, "table_row_min_words": 3}):
        assert pack.get("table_row_min_words") == 3 and not check_numbers([3], "three years")
    assert pack.get("table_row_min_words") == 8 and check_numbers([3], "three years")
    assert pack.validate({"table_row_min_words": True, "colour": "red", "number_words": "yes"}) == [
        "unknown setting colour", "number_words must be bool", "table_row_min_words must be int"]
    assert pack.validate({"table_row_min_words": 3, "model": "gemma4:e4b"}) == []


def test_a_regression_case_passes_or_fails_by_pack_and_rollback_restores_it():
    good, bad = {"table_row_min_words": 3}, {"table_row_min_words": 8}
    assert regression.evaluate({"v": items_with(good)}, [CASE])["passed"] == 1          # "Cookie banner manager" (3 words) is an item
    gate = regression.evaluate({"v": items_with(bad)}, [CASE])
    assert gate["failed"] == 1 and gate["cases"][0]["found"] is False                   # the stricter pack loses it: the gate fails
    assert regression.evaluate({"v": items_with(good)}, [CASE])["passed"] == 1          # back to the previous pack: same result again


def test_expected_fields_and_absent_items():
    items = items_with({"table_row_min_words": 3})
    hit = next(i for i in items if regression.matches(i, CASE))
    ok = {**CASE, "expected": {"present": True, "modality": hit["modality"], "category": hit["category"]}}
    wrong = {**CASE, "expected": {"present": True, "category": "legal"}}
    absent = {**CASE, "quote": "Bidder shall dance", "expected": {"present": False}}
    r = regression.evaluate({"v": items}, [ok, wrong, absent])
    assert [c["passed"] for c in r["cases"]] == [True, False, True]


def test_llm_for_swaps_the_model_only_when_the_pack_names_one():
    class Fake:
        DEFAULTS = {"temperature": 0.0}

        def __init__(self, model, url="u"):
            self.model, self.url = model, url
    base = Fake("gemma4:e4b")
    with pack.applied({"table_row_min_words": 5}):
        assert pack.llm_for(base) is base
    with pack.applied({"model": "qwen3.5:4b", "model_options": {"num_ctx": 4096}}):
        other = pack.llm_for(base)
        assert other.model == "qwen3.5:4b" and other.DEFAULTS == {"temperature": 0.0, "num_ctx": 4096}
