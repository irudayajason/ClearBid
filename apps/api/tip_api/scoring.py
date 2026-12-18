"""Scoring scenarios (P5, FR-29, decision D-012). Pure arithmetic, no model; Document 05 section C8:

    S = (Clow / C) x X x 100 + (T / Thigh) x (1 - X) x 100,   X = the commercial weight read from the tender

Golden test: the RFP p.35 worked example (T 75, 80, 90; C 120, 100, 110; X 0.30) gives 83.3, 92.2 and 97.3.
L1 ranks technically qualified bidders by price alone. price_to_win finds the highest price at which one bidder
still ranks first, all other bids unchanged.
"""
from decimal import ROUND_HALF_UP, Decimal


def _d(v) -> Decimal:
    return Decimal(str(v))


def qcbs(bidders: list[dict], x) -> list[dict]:
    """bidders: [{name, technical, price}] -> each with tech_part (A), price_part (B), score (S) and rank (H-1 first)."""
    x = _d(x)
    if not (Decimal(0) < x < Decimal(1)):
        raise ValueError("the commercial weight must be between 0 and 1")
    if not bidders:
        return []
    if any(_d(b["price"]) <= 0 or _d(b["technical"]) < 0 for b in bidders):
        raise ValueError("prices must be above zero and marks zero or more")
    t_high = max(_d(b["technical"]) for b in bidders)
    c_low = min(_d(b["price"]) for b in bidders)
    if t_high == 0:
        raise ValueError("at least one bidder needs technical marks above zero")
    out = []
    for b in bidders:
        a = _d(b["technical"]) / t_high * (1 - x) * 100
        p = c_low / _d(b["price"]) * x * 100
        out.append({"name": b["name"], "technical": float(b["technical"]), "price": float(b["price"]),
                    "tech_part": float(a.quantize(Decimal("0.001"), ROUND_HALF_UP)), "price_part": float(p.quantize(Decimal("0.001"), ROUND_HALF_UP)),
                    "score": float((a + p).quantize(Decimal("0.001"), ROUND_HALF_UP)), "_s": a + p})
    order = sorted(out, key=lambda r: r["_s"], reverse=True)
    for i, r in enumerate(order, 1):
        r["rank"] = f"H-{i}"
    for r in out:
        r.pop("_s")
    return out


def l1(bidders: list[dict]) -> list[dict]:
    order = sorted(bidders, key=lambda b: _d(b["price"]))
    ranks = {id(b): f"L-{i}" for i, b in enumerate(order, 1)}
    return [{"name": b["name"], "technical": float(b.get("technical") or 0), "price": float(b["price"]), "rank": ranks[id(b)]} for b in bidders]


def price_to_win(bidders: list[dict], ours: str, x, method: str = "qcbs") -> float | None:
    """Highest price (to the rupee) at which `ours` ranks first, everything else unchanged. None if no price wins."""
    others = [b for b in bidders if b["name"] != ours]
    me = next((b for b in bidders if b["name"] == ours), None)
    if not me or not others:
        return None
    if method == "l1":
        return float(min(_d(b["price"]) for b in others) - 1)

    def wins(price: Decimal) -> bool:
        trial = [*others, {**me, "price": price}]
        res = {r["name"]: r for r in qcbs(trial, x)}
        return res[ours]["rank"] == "H-1" and all(res[ours]["score"] > res[b["name"]]["score"] for b in others)

    lo, hi = Decimal(1), max(_d(b["price"]) for b in bidders) * 10
    if not wins(lo):
        return None
    if wins(hi):
        return float(hi)
    for _ in range(80):                         # bisection on price; the score falls as the price rises
        mid = (lo + hi) / 2
        if wins(mid):
            lo = mid
        else:
            hi = mid
    return float(lo.quantize(Decimal("1"), rounding="ROUND_FLOOR"))
