"""P5 (decision D-012, FR-29): the scoring formula of Document 05 C8 and the price to win."""
import pytest

from tip_api.scoring import l1, price_to_win, qcbs

EXAMPLE = [{"name": "AAA", "technical": 75, "price": 120}, {"name": "BBB", "technical": 80, "price": 100},
           {"name": "CCC", "technical": 90, "price": 110}]


def test_rfp_worked_example():
    got = {r["name"]: r for r in qcbs(EXAMPLE, 0.30)}
    assert [round(got[n]["score"], 1) for n in ("AAA", "BBB", "CCC")] == [83.3, 92.2, 97.3]
    assert (round(got["AAA"]["tech_part"], 1), got["AAA"]["price_part"]) == (58.3, 25.0) and got["CCC"]["rank"] == "H-1"


def test_price_to_win_is_the_highest_winning_price():
    p = price_to_win(EXAMPLE, "AAA", 0.30)
    def rank(price):
        return {r["name"]: r for r in qcbs([EXAMPLE[1], EXAMPLE[2], {**EXAMPLE[0], "price": price}], 0.30)}["AAA"]["rank"]
    assert rank(p) == "H-1" and rank(p + 1) != "H-1"
    assert price_to_win(EXAMPLE, "CCC", 0.30) >= 110                     # already first at its own price


def test_l1_and_bad_inputs():
    assert [r["rank"] for r in l1(EXAMPLE)] == ["L-3", "L-1", "L-2"]
    with pytest.raises(ValueError):
        qcbs(EXAMPLE, 1.2)
    with pytest.raises(ValueError):
        qcbs([{"name": "A", "technical": 0, "price": 10}], 0.3)
