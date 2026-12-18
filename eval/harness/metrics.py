"""Evaluation harness metrics (T-202). Gold labels come only from human-verified files under eval/labels/.

Matching rule: a prediction matches a gold requirement on the same doc and page when their quotes overlap
by at least MATCH (character-level ratio after normalisation). Each gold item matches at most once.
"""
import csv
import re
from difflib import SequenceMatcher
from pathlib import Path

MATCH = 0.6


def _n(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def load_gold(path: Path) -> list[dict]:
    """Rows of a requirements.csv; rows without a labeller are refused, so machine output cannot pass as gold."""
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    unlabelled = [r["label_id"] for r in rows if not r.get("labeller", "").strip()]
    if unlabelled:
        raise ValueError(f"{len(unlabelled)} gold rows have no human labeller, e.g. {unlabelled[:3]}")
    return rows


def match(pred: list[dict], gold: list[dict]) -> list[tuple[int, int]]:
    pairs, used = [], set()
    for i, p in enumerate(pred):
        best, bj = 0.0, None
        for j, g in enumerate(gold):
            if j in used or str(p.get("page")) != str(g.get("page")) or p.get("doc_id") != g.get("doc_id"):
                continue
            a, b = _n(p["quote"]), _n(g["quote"])
            r = 1.0 if a and (a in b or b in a) else SequenceMatcher(None, a, b).ratio()
            if r > best:
                best, bj = r, j
        if bj is not None and best >= MATCH:
            used.add(bj)
            pairs.append((i, bj))
    return pairs


def prf(pred: list[dict], gold: list[dict]) -> dict:
    pairs = match(pred, gold)
    tp = len(pairs)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    mand = [j for j, g in enumerate(gold) if g.get("modality") == "mandatory"]
    hit = {j for _, j in pairs}
    return {"tp": tp, "pred": len(pred), "gold": len(gold), "precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4),
            "mandatory_gold": len(mand), "mandatory_recall": round(sum(j in hit for j in mand) / len(mand), 4) if mand else None}


def recall_at_k(ranked: list[list[str]], relevant: list[set[str]], k: int = 10) -> float:
    """Share of queries with at least one relevant id in the top k."""
    hits = sum(bool(set(r[:k]) & rel) for r, rel in zip(ranked, relevant))
    return round(hits / len(relevant), 4) if relevant else 0.0
