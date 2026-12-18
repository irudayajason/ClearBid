"""Regression cases (P7, decision D-014): a reviewer's correction becomes a case that every new pack must pass.

A case is a quote on a page of a stored document with what the extractor must produce there: an item or no item, and
optionally its category, modality and "may reject the bid" flag. The rule extractor runs on the case's page with the
pack's settings; an item matches the case when one of its sources is on that page and its quote contains the case's
quote or is contained in it. The model pass is not part of the gate (about 30 s a window); see D-014.
"""
import re


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w%.]+", " ", (s or "").lower()).split())


def matches(item: dict, case: dict) -> bool:
    q = _norm(case["quote"])
    for s in item.get("sources", []):
        if s["page"] != case["page"]:
            continue
        t = _norm(s["quote"])
        if q and t and (q in t or t in q):
            return True
    return False


def check(items: list[dict], case: dict) -> dict:
    """{case_id, passed, found, got} for one case against the items extracted from its document."""
    exp = case["expected"]
    hits = [i for i in items if matches(i, case)]
    want_present = exp.get("present", True)
    passed = bool(hits) == want_present
    got = [{"category": h["category"], "modality": h["modality"], "disqualifying": bool(h.get("disqualifying"))} for h in hits[:3]]
    if passed and want_present:
        fields = {k: exp[k] for k in ("category", "modality", "disqualifying") if k in exp and exp[k] is not None}
        passed = any(all(g[k] == v for k, v in fields.items()) for g in got)
    return {"case_id": case["case_id"], "passed": passed, "found": bool(hits), "got": got}


def evaluate(items_by_version: dict[str, list[dict]], cases: list[dict]) -> dict:
    results = [check(items_by_version.get(c["document_version_id"], []), c) for c in cases]
    passed = sum(r["passed"] for r in results)
    return {"cases": results, "passed": passed, "failed": len(results) - passed, "total": len(results)}
