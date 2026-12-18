"""Compliance mapping (P5, FR-14, FR-15, decision D-012): does a product's or the company's documentation support a
tender requirement? The hub retrieves candidate passages (full-text search over the evidence library) and sends them
with each requirement; this module decides, in this order:

1. Numbers, by code. When the requirement states a quantity with a unit ("at least 16 GB RAM", "2000 CC") and a
   passage states the same unit, the values are compared exactly: 32 GB meets 16 GB, 200 CC never meets 2000 CC.
2. The local model as a judge, when no number decides it. It must name a passage and copy a quote from it; the quote
   is checked against the passage and the PDF page. A "supports" verdict whose quote cannot be found is not evidence.
3. Otherwise insufficient_evidence: the closest verified passage is attached for the reviewer, never as proof.

Rules that always hold (contract compliance-result, Document 05): compliant has at least one verified quote;
insufficient_evidence is never upgraded; every result needs review; confidence is computed, never asked of the model.
"""
import re
import uuid
from decimal import Decimal, InvalidOperation

from aiengine.validate import check_quote

VERSION = "0.1.0"
UNITS = {"gb": "gb", "gib": "gb", "tb": "tb", "mb": "mb", "ghz": "ghz", "mhz": "mhz", "gbps": "gbps", "mbps": "mbps", "cc": "cc",
         "%": "%", "percent": "%", "hours": "hours", "hrs": "hours", "hr": "hours", "days": "days", "years": "years", "yrs": "years",
         "months": "months", "users": "users", "cores": "cores", "vcpu": "cores", "vcpus": "cores", "kva": "kva", "kw": "kw",
         "watts": "w", "w": "w", "inch": "inch", "inches": "inch", "mm": "mm", "tps": "tps", "rpm": "rpm", "ms": "ms",
         "seconds": "s", "sec": "s", "nodes": "nodes", "licenses": "licences", "licences": "licences", "ports": "ports"}
QTY = re.compile(r"(?P<op>at\s+least|minimum(?:\s+of)?|min\.?|not\s+less\s+than|>=|≥|more\s+than|greater\s+than|up\s*to|maximum(?:\s+of)?|"
                 r"max\.?|not\s+more\s+than|<=|≤|less\s+than|within)?\s*(?P<n>\d+(?:[.,]\d+)?)\s*(?P<unit>"
                 + "|".join(sorted((re.escape(u) for u in UNITS), key=len, reverse=True)) + r")(?![a-z])", re.I)
LTE = re.compile(r"up\s*to|maximum|max|not\s+more\s+than|<=|≤|less\s+than|within", re.I)
SENT = re.compile(r"(?<=[.;])\s+|\n+")
STATUS_CODE = {"compliant": "C", "partially_compliant": "PC", "non_compliant": "NC"}
SYSTEM = ("You check whether a vendor document supports one tender requirement. Read only the numbered passages. "
          "Answer with JSON only. Copy the quote exactly from one passage; never invent text.")
SCHEMA = {"type": "object", "required": ["verdict", "passage", "quote", "reason"],
          "properties": {"verdict": {"type": "string", "enum": ["supports", "partly", "contradicts", "silent"]},
                         "passage": {"type": "integer"}, "quote": {"type": "string"}, "reason": {"type": "string"}}}


def quantities(text: str) -> list[tuple[str, Decimal, str]]:
    """(op, value, canonical unit) for every number with a unit in the text."""
    out = []
    for m in QTY.finditer(text):
        try:
            v = Decimal(m.group("n").replace(",", ""))
        except InvalidOperation:
            continue
        op = "lte" if m.group("op") and LTE.match(m.group("op")) else "gte"
        out.append((op, v, UNITS[m.group("unit").lower()]))
    return out


def meets(op: str, need: Decimal, have: Decimal) -> bool:
    return have <= need if op == "lte" else have >= need


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT.split(text) if s.strip()]


def _verify(quote: str, cand: dict, texts: dict[str, dict[int, str]]) -> str:
    page = texts.get(cand["document_version_id"], {}).get(cand["page"], "")
    return check_quote(quote, page)


def _evidence(quote: str, cand: dict, ver: str) -> dict:
    return {"document_version_id": cand["document_version_id"], "page": cand["page"], "bbox": cand.get("bbox"),
            "block_id": cand.get("block_id"), "table_id": cand.get("table_id"), "row": None, "quote": quote[:2000],
            "verification": ver, "source_url": None}


def _result(item, subject, run_id, status, evidence, remark, reasoning, confidence, decided_by):
    return {"result_id": str(uuid.uuid4()), "requirement_id": item["requirement_id"], "subject": subject, "status": status,
            "response_code": STATUS_CODE.get(status), "evidence": evidence, "remark_draft": remark, "reasoning": reasoning,
            "confidence": round(max(0.0, min(1.0, confidence)), 3), "needs_review": True, "review_status": "pending", "run_id": run_id,
            "_decided_by": decided_by}


def numeric(item: dict, texts) -> tuple[str, dict, str] | None:
    """(status, evidence, reasoning) when a verified passage states the requirement's quantity in the same unit."""
    need = quantities(item["text"])
    if not need:
        return None
    op, value, unit = need[0]
    best_fail = None
    for cand in item.get("candidates", []):
        for s in _sentences(cand["text"]):
            for _, have, u in quantities(s):
                if u != unit:
                    continue
                ver = _verify(s, cand, texts)
                if ver == "unverified":
                    continue
                why = f"{have} {unit} {'meets' if meets(op, value, have) else 'does not meet'} {'at most' if op == 'lte' else 'at least'} {value} {unit}"
                if meets(op, value, have):
                    return "compliant", _evidence(s, cand, ver), why
                best_fail = best_fail or ("non_compliant", _evidence(s, cand, ver), why)
    return best_fail


def render(item: dict) -> str:
    lines = [f"Requirement: {item['text']}", "", "Passages:"]
    for i, c in enumerate(item.get("candidates", []), 1):
        lines.append(f"[{i}] ({c.get('title') or 'document'}, page {c['page']}) {c['text'][:1500]}")
    return "\n".join(lines)


def judge(llm, item: dict, texts) -> tuple[str, dict | None, str, float] | None:
    """Ask the model; return (status, evidence or None, reasoning, model agreement factor) or None if unusable."""
    cands = item.get("candidates", [])
    if not cands:
        return None
    try:
        obj, _ = llm.generate_json(SYSTEM, render(item), SCHEMA, {"num_predict": 512})
    except Exception as exc:
        if getattr(exc, "fatal", False):
            raise
        return None
    if not isinstance(obj, dict) or obj.get("verdict") not in SCHEMA["properties"]["verdict"]["enum"]:
        return None
    verdict, quote, reason = obj["verdict"], str(obj.get("quote") or "").strip(), str(obj.get("reason") or "")[:500]
    if verdict == "silent":
        return "insufficient_evidence", None, f"Model: none of the passages addresses it. {reason}".strip(), 1.0
    n = obj.get("passage")
    if not isinstance(n, int) or not 1 <= n <= len(cands) or not quote:
        return None
    cand = cands[n - 1]
    if check_quote(quote, cand["text"]) == "unverified":
        return None                                          # the quote is not in the passage it names
    ver = _verify(quote, cand, texts)
    if ver == "unverified":
        return None
    status = {"supports": "compliant", "partly": "partially_compliant", "contradicts": "non_compliant"}[verdict]
    need, note = quantities(item["text"]), ""
    if status == "compliant" and need:                     # a number the model did not show in its quote
        op, value, unit = need[0]
        if not any(u == unit and meets(op, value, have) for _, have, u in quantities(quote)):
            status, note = "partially_compliant", f"The quote does not show {value} {unit}. "
    return status, _evidence(quote, cand, ver), f"{note}Model: {reason}", 1.0


def remark(status: str, subject_name: str, ev: dict | None, title: str | None) -> str:
    where = f"{title or 'document'}, page {ev['page']}" if ev else ""
    if status == "compliant":
        return f"Complied. {subject_name}: {where}."
    if status == "partially_compliant":
        return f"Partly complied. {subject_name}: {where}. Details to be confirmed."
    if status == "non_compliant":
        return f"Not complied. {subject_name}: {where}."
    return "No supporting passage found in the documents provided."


def assess(item: dict, subject: dict, subject_name: str, texts: dict, llm, run_id: str) -> dict:
    cands = item.get("candidates", [])
    title = lambda ev: next((c.get("title") for c in cands if ev and c["document_version_id"] == ev["document_version_id"]), None)  # noqa: E731
    # Administrative clauses can combine thresholds, exceptions and alternatives. A same-unit number alone cannot decide them.
    n = numeric(item, texts) if item.get("category") in (None, "technical", "scope", "bom") else None
    if n:
        status, ev, why = n
        conf = 0.9 if ev["verification"] == "verbatim" else 0.8
        return _result(item, subject, run_id, status, [ev], remark(status, subject_name, ev, title(ev)), why, conf, "numbers")
    j = judge(llm, item, texts) if llm else None
    if j:
        status, ev, why, _ = j
        conf = (0.75 if ev and ev["verification"] == "verbatim" else 0.65) if ev else 0.3
        return _result(item, subject, run_id, status, [ev] if ev else [], remark(status, subject_name, ev, title(ev)), why, conf, "model")
    closest = None
    for c in cands[:1]:
        s = _sentences(c["text"])[:1]
        if s and (ver := _verify(s[0], c, texts)) != "unverified":
            closest = _evidence(s[0], c, ver)
    why = "Closest passage attached for the reviewer; it was not judged." if closest else "No passage in the selected documents matches."
    return _result(item, subject, run_id, "insufficient_evidence", [closest] if closest else [],
                   remark("insufficient_evidence", subject_name, None, None), why, 0.2 if closest else 0.0, "none")
