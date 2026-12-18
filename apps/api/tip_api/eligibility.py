"""Eligibility self-assessment (P6a, FR-27, decision D-011). Fixed rules, no model: numbers and dates are compared by code.

Each eligibility requirement of a tender is matched to one kind of check by its words (turnover, net worth, years in
existence, certificates, past orders, staff), its threshold is read from the reviewed value, the normalised value or
the quote, and it is compared with the company's evidence records. The result is one of:

- met: the records satisfy the threshold;
- not_met: the records exist and do not satisfy it (or a certificate has expired);
- data_not_found: no record of that kind exists, so nothing can be said ("data not found", R2 9:17);
- needs_review: no fixed rule applies, or a person must judge (for example whether an order is "similar work").

A requirement a reviewer rejected is skipped; a corrected value replaces the extracted threshold.
"""
import re
from datetime import date, datetime
from decimal import Decimal

WORDS = {w: i for i, w in enumerate(["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                                      "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
                                      "nineteen", "twenty"])}
NUM = r"(\d+(?:\.\d+)?|" + "|".join(WORDS) + r")"
PAREN = r"(?:\(\s*(?:\d+|" + "|".join(WORDS) + r")\s*\)\s*)?"      # "2 (two)" or "two (2)"
SCALE = {"crore": Decimal(10_000_000), "crores": Decimal(10_000_000), "cr": Decimal(10_000_000), "lakh": Decimal(100_000),
         "lakhs": Decimal(100_000), "lac": Decimal(100_000), "lacs": Decimal(100_000), "million": Decimal(1_000_000), "mn": Decimal(1_000_000)}
MONEY = re.compile(r"(?:(?P<cur>rs\.?|inr|₹)\s*)?(?P<n>\d[\d,]*(?:\.\d+)?)\s*(?:/-)?\s*(?P<unit>crores?|cr\b\.?|lakhs?|lacs?|million|mn\b)?"
                   r"(?:\s*\(s\))?", re.I)
YEARS = re.compile(NUM + r"\s*" + PAREN + r"(?:full\s+|financial\s+|calendar\s+)?(?:years?|yrs?)\b", re.I)
WINDOW = re.compile(r"(?:last|past|preceding|previous)\s+" + NUM + r"\s*" + PAREN + r"(?:financial\s+|calendar\s+)?years?", re.I)
CERT = re.compile(r"ISO\s*/?\s*(?:IEC\s*)?\d{4,5}|CMMI(?:[\s-]*(?:ML|level|L)\s*-?\s*\d)?|SOC\s*2|PCI[\s-]*DSS|STQC|CERT-?In", re.I)
COUNT = re.compile(r"(?:at\s*least|minimum(?:\s+of)?|min\.?|not\s+less\s+than)\s+" + NUM + r"\s*" + PAREN + r""
                   r"(?:similar|purchase|work|orders?|projects?|clients?|customers?|implementations?|installations?|assignments?|contracts?)", re.I)
STAFF = re.compile(NUM + r"\s*" + PAREN + r"(?:or\s+more\s+)?(?:full[- ]time\s+|permanent\s+|technical\s+|certified\s+)*"
                   r"(?:employees|professionals|engineers|staff|manpower|personnel|resources)\b", re.I)

KINDS = [
    ("net_worth", re.compile(r"net[\s-]*worth", re.I)),
    ("turnover", re.compile(r"turn[\s-]*over", re.I)),
    ("certification", re.compile(r"ISO\s*/?\s*(?:IEC\s*)?\d{4,5}|CMMI|SOC\s*2|PCI[\s-]*DSS|STQC|CERT-?In", re.I)),
    ("purchase_order", re.compile(r"(purchase|work)\s+orders?|similar\s+(projects?|works?|orders?|assignments?|implementations?)|"
                                  r"completion\s+certificates?|executed|implemented\s+.{0,40}(projects?|solutions?)", re.I)),
    ("employee_count", re.compile(r"\b(employees|on\s+(its|their)\s+payroll|manpower|professionals\s+on)\b", re.I)),
    ("incorporation", re.compile(r"in\s+existence|incorporated|registered\s+(under|in\s+india|as\s+a\s+company)|"
                                 r"years?\s+of\s+(operation|existence)|operating\s+(in\s+india\s+)?(for|since)|experience\s+of\s+" + NUM
                                 + r"\s*" + PAREN + r"years?\s+(in\s+india|as\s+a)", re.I)),
]


def number(s: str) -> Decimal:
    s = s.lower()
    return Decimal(WORDS[s]) if s in WORDS else Decimal(s)


def to_inr(n: Decimal, unit: str | None) -> Decimal:
    u = (unit or "").lower().rstrip(".").strip()
    for k, v in SCALE.items():
        if u.endswith(k) or u == k:
            return n * v
    return n


def amounts(text: str) -> list[Decimal]:
    """Money in the text, in rupees. A bare number counts only with a currency sign or a lakh/crore unit."""
    out = []
    for m in MONEY.finditer(text):
        if not (m.group("cur") or m.group("unit")):
            continue
        try:
            out.append(to_inr(Decimal(m.group("n").replace(",", "")), m.group("unit")))
        except Exception:
            continue
    return [a for a in out if a > 0]


def threshold_amount(req: dict) -> list[Decimal]:
    v = (req.get("reviewed_value") or {}) if req.get("review_status") == "corrected" else {}
    if v.get("value") not in (None, ""):
        unit = v.get("unit") or (req.get("normalized") or {}).get("unit") or ""
        try:
            return [to_inr(Decimal(str(v["value"]).replace(",", "")), unit.replace("INR", "").strip() or None)]
        except Exception:
            pass
    n = req.get("normalized") or {}
    if isinstance(n.get("value"), (int, float)) and n.get("operator") in ("gte", "gt", "eq") and "INR" in (n.get("unit") or ""):
        first = to_inr(Decimal(str(n["value"])), n["unit"].replace("INR", "").strip() or None)
        rest = [a for a in amounts(req["text"]) if a != first]
        return [first, *rest]
    return amounts(req["text"])


def years_in(text: str) -> Decimal | None:
    m = YEARS.search(text)
    return number(m.group(1)) if m else None


def full_years(since: date, ref: date) -> int:
    return ref.year - since.year - ((ref.month, ref.day) < (since.month, since.day))


def fy_start(period: str | None) -> int:
    m = re.search(r"(\d{4})", period or "")
    return int(m.group(1)) if m else 0


def _d(v) -> date | None:
    if not v:
        return None
    if isinstance(v, date):
        return v
    try:
        return datetime.fromisoformat(str(v)[:10]).date()
    except ValueError:
        return None


def valid(e: dict, ref: date) -> bool:
    return e.get("valid_to") is None or _d(e["valid_to"]) >= ref


def classify(text: str) -> str | None:
    for kind, rx in KINDS:
        if rx.search(text):
            return kind
    return None


def _fmt(n: Decimal) -> str:
    if n >= 10_000_000:
        return f"Rs. {(n / 10_000_000).quantize(Decimal('0.01')).normalize()} crore"
    if n >= 100_000:
        return f"Rs. {(n / 100_000).quantize(Decimal('0.01')).normalize()} lakh"
    return f"Rs. {n.normalize()}"


def assess_one(req: dict, ev: list[dict], ref: date) -> dict:
    text = req["text"]
    kind = classify(text)
    out = {"check": kind or "other", "status": "needs_review", "threshold": None, "company_value": None, "evidence_ids": [], "reason": ""}
    mine = [e for e in ev if e["kind"] == kind] if kind else []

    if kind == "turnover":
        th = threshold_amount(req)
        if not th:
            out["reason"] = "No amount could be read from the requirement; check it yourself."
            return out
        general = th[0]
        relaxed = min(th[1:]) if len(th) > 1 and re.search(r"\bMSE|micro|start[\s-]*ups?", text, re.I) else None
        regs = [e for e in ev if e["kind"] == "registration" and valid(e, ref)]
        is_mse = any(re.search(r"\b(MSE|MSME|udyam|micro|small)\b", f"{e['title']} {(e['fact'] or {}).get('value_text', '')}", re.I) for e in regs)
        is_startup = any(re.search(r"start[\s-]*up|DPIIT", f"{e['title']} {(e['fact'] or {}).get('value_text', '')}", re.I) for e in regs)
        relax = relaxed is not None and (is_mse or is_startup)
        use = relaxed if relax else general
        n = int(number(WINDOW.search(text).group(1))) if WINDOW.search(text) else 3
        years = sorted((e for e in mine if (e["fact"] or {}).get("amount") is not None), key=lambda e: fy_start((e["fact"] or {}).get("period")),
                       reverse=True)[:n]
        out["threshold"] = _fmt(use) + (" (MSE / start-up relaxation)" if relax else "")
        if not years:
            out.update(status="data_not_found", reason="No turnover is recorded in the company profile.")
            return out
        vals = [Decimal(str(e["fact"]["amount"])) for e in years]
        each = bool(re.search(r"\b(each|every|all)\s+(of\s+the\s+)?(last|preceding|financial)", text, re.I))
        value = min(vals) if each else sum(vals) / len(vals)
        out["company_value"] = f"{_fmt(value)} ({'lowest' if each else 'average'} of {len(vals)} year(s))"
        out["evidence_ids"] = [str(e["id"]) for e in years]
        if len(years) < n:
            out.update(status="data_not_found", reason=f"Only {len(years)} of the last {n} years' turnover is recorded.")
        else:
            out.update(status="met" if value >= use else "not_met",
                       reason=f"{'Lowest' if each else 'Average'} turnover {_fmt(value)} against {_fmt(use)} required.")
        return out

    if kind == "net_worth":
        latest = max((e for e in mine if (e["fact"] or {}).get("amount") is not None), key=lambda e: fy_start((e["fact"] or {}).get("period")), default=None)
        th = threshold_amount(req)
        positive = bool(re.search(r"positive", text, re.I))
        out["threshold"] = "positive" if positive or not th else _fmt(th[0])
        if not latest:
            out.update(status="data_not_found", reason="No net worth is recorded in the company profile.")
            return out
        v = Decimal(str(latest["fact"]["amount"]))
        need = Decimal(0) if positive or not th else th[0]
        ok = v > 0 if positive or not th else v >= need
        out.update(status="met" if ok else "not_met", company_value=f"{_fmt(v)} ({latest['fact'].get('period') or 'latest'})",
                   evidence_ids=[str(latest["id"])], reason=f"Net worth {_fmt(v)} against {out['threshold']} required.")
        return out

    if kind == "incorporation":
        n = years_in(text)
        inc = next((e for e in mine if _d((e["fact"] or {}).get("date"))), None)
        out["threshold"] = f"{n} years" if n is not None else None
        if n is None:
            out["reason"] = "No number of years could be read from the requirement."
            return out
        if not inc:
            out.update(status="data_not_found", reason="No incorporation date is recorded in the company profile.")
            return out
        since = _d(inc["fact"]["date"])
        age = full_years(since, ref)
        out.update(status="met" if age >= n else "not_met", company_value=f"{age} full years (since {since.isoformat()})",
                   evidence_ids=[str(inc["id"])], reason=f"In existence {age} full years on {ref.isoformat()} against {n} required.")
        return out

    if kind == "certification":
        names = {re.sub(r"[\s/-]|IEC", "", m.group(0), flags=re.I).upper() for m in CERT.finditer(text)}
        out["threshold"] = ", ".join(sorted(names))
        results = []
        for name in sorted(names):
            hits = [e for e in mine if name in re.sub(r"[\s/-]|IEC", "", e["title"], flags=re.I).upper()]
            live = [e for e in hits if valid(e, ref)]
            results.append((name, hits, live))
            out["evidence_ids"] += [str(e["id"]) for e in hits]
        if not results:
            return out
        if any(not hits for _, hits, _ in results):
            missing = [n for n, h, _ in results if not h]
            out.update(status="data_not_found", reason=f"No certificate recorded for {', '.join(missing)}.")
        elif any(not live for _, _, live in results):
            expired = [n for n, _, l in results if not l]
            out.update(status="not_met", reason=f"The recorded certificate for {', '.join(expired)} has expired.")
        else:
            out.update(status="met", reason="A valid certificate is recorded for each one.")
        out["company_value"] = "; ".join(f"{e['title']} (to {e['valid_to'] or 'no end date'})" for e in mine if str(e["id"]) in out["evidence_ids"])
        return out

    if kind == "purchase_order":
        need = int(number(COUNT.search(text).group(1))) if COUNT.search(text) else 1
        th = threshold_amount(req)
        win = WINDOW.search(text)
        since = date(ref.year - int(number(win.group(1))), ref.month, min(ref.day, 28)) if win else None
        out["threshold"] = f"{need} order(s)" + (f" of at least {_fmt(th[0])}" if th else "") + (f" since {since.isoformat()}" if since else "")
        orders = [e for e in ev if e["kind"] in ("purchase_order", "completion_certificate")]
        if not orders:
            out.update(status="data_not_found", reason="No purchase orders or completion certificates are recorded.")
            return out
        ok = [e for e in orders if (not th or Decimal(str((e["fact"] or {}).get("amount") or 0)) >= th[0])
              and (not since or (_d((e["fact"] or {}).get("date")) or date.min) >= since)]
        out["evidence_ids"] = [str(e["id"]) for e in ok]
        out["company_value"] = f"{len(ok)} of {len(orders)} recorded order(s) meet the value and date"
        out.update(status="needs_review" if len(ok) >= need else "not_met",
                   reason=(f"{len(ok)} order(s) meet the value and date; confirm they are similar work." if len(ok) >= need
                           else f"Only {len(ok)} recorded order(s) meet the value and date; {need} needed."))
        return out

    if kind == "employee_count":
        m = STAFF.search(text)
        rec = max(mine, key=lambda e: str(e.get("valid_from") or ""), default=None)
        if not m:
            out["reason"] = "No number of staff could be read from the requirement."
            return out
        n = number(m.group(1))
        out["threshold"] = f"{n} staff"
        if not rec or (rec["fact"] or {}).get("count") is None:
            out.update(status="data_not_found", reason="No staff count is recorded in the company profile.")
            return out
        have = Decimal(str(rec["fact"]["count"]))
        out.update(status="met" if have >= n else "not_met", company_value=f"{have} staff", evidence_ids=[str(rec["id"])],
                   reason=f"{have} staff recorded against {n} required.")
        return out

    out["reason"] = "No fixed rule covers this criterion; judge it against the company's documents."
    return out


def assess(reqs: list[dict], evidence: list[dict], ref: date) -> dict:
    """{items: [...], counts: {...}}. Rejected items and items with no source (GeM 'not stated') are skipped."""
    ev = [e for e in evidence if e.get("is_active", True)]
    items, seen = [], set()
    for r in reqs:
        if r["category"] != "eligibility" or r.get("review_status") == "rejected" or r["modality"] == "not_stated":
            continue
        key = " ".join(r["text"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        res = assess_one(r, ev, ref)
        items.append({"requirement_id": str(r["id"]), "text": r["text"][:600], "mandatory": r["modality"] == "mandatory",
                      "disqualifying": bool(r.get("disqualifying")), "page": r.get("page"),
                      "document_version_id": str(r["document_version_id"]) if r.get("document_version_id") else None, **res})
    order = {"not_met": 0, "data_not_found": 1, "needs_review": 2, "met": 3}
    items.sort(key=lambda i: (order[i["status"]], not i["mandatory"], i["page"] or 0))
    counts = {k: sum(1 for i in items if i["status"] == k) for k in order}
    return {"items": items, "counts": counts, "assessed_on": ref.isoformat()}
