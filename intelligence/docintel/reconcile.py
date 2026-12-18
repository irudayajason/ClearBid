"""Conflicts between the documents of one tender (P4-02, decision D-006). Deterministic: no model.

The GeM bid states a fixed set of facts in fixed fields (docintel.gem_fields). The RFP, corrigenda and annexures often
state the same facts in their own words. For each fact this module finds every statement of it in the other documents,
reads its value, and reports a conflict when a value differs from the GeM bid's:

  min_avg_turnover     turnover amount                       (INR lakh)         critical
  mse_relaxation       MSE turnover/experience relaxation    (Yes / No)         critical
  startup_relaxation   startup relaxation                    (Yes / No)         critical
  past_experience      years of past experience              (years)            critical
  emd_amount           EMD / bid security amount             (INR)              critical
  offer_validity_days  bid validity                          (days)             major
  epbg_percent         performance guarantee                 (%)                major
  bid_end, bid_opening closing and opening date and time                        major

Every quote is the sentence (or table row) the value was read from, verified against the PDF text layer like any
other evidence (aiengine.extract.verify_on_page); an unverifiable statement is never used. Every comparison, agreeing
or not, is returned in `checks` so a report can show what was compared, not only what disagreed.
"""
import re
import uuid
from datetime import datetime

from aiengine.extract import verify_on_page
from aiengine.windows import Unit
from docintel.obligations import _sentences

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
MONEY = re.compile(r"(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d+)?)\s*(crores?|cr\b\.?|lakhs?|lacs?)?", re.I)
DATE_WORDS = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+(\d{4})"
                        r"(?:\s*(?:at|,)?\s*(\d{1,2})[:.](\d{2})\s*([ap])\.?\s*m\.?)?", re.I)
DATE_NUM = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})(?:\s*(?:at|,)?\s*(\d{1,2})[:.](\d{2})(?::\d{2})?\s*(?:([ap])\.?\s*m\.?)?)?", re.I)
SEVERITY = {"min_avg_turnover": "critical", "mse_relaxation": "critical", "startup_relaxation": "critical",
            "past_experience_years": "critical", "emd_amount": "critical", "offer_validity_days": "major", "epbg_percent": "major",
            "bid_end": "major", "bid_opening": "major"}
LABEL = {"min_avg_turnover": "Minimum average annual turnover", "mse_relaxation": "MSE relaxation in turnover or experience",
         "startup_relaxation": "Startup relaxation in turnover or experience", "past_experience_years": "Years of past experience",
         "emd_amount": "EMD (bid security) amount", "offer_validity_days": "Bid validity", "epbg_percent": "Performance guarantee",
         "bid_end": "Bid closing date and time", "bid_opening": "Bid opening date and time"}


def inr(rupees: float) -> str:
    """Indian style: 1,00,00,000 is shown as 1 crore, 7,50,00,000 as 7.5 crore, 50,00,000 as 50 lakh."""
    if rupees >= 1e7:
        return f"₹{rupees / 1e7:g} crore"
    if rupees >= 1e5:
        return f"₹{rupees / 1e5:g} lakh"
    return f"₹{rupees:,.0f}"


def lakh(amount: str, unit: str | None) -> float:
    v = float(amount.replace(",", ""))
    u = (unit or "").lower()
    if u.startswith("cr"):
        return v * 100
    if u.startswith(("lakh", "lac")):
        return v
    return v / 100000                           # plain rupees


def when(text: str) -> datetime | None:
    m = DATE_WORDS.search(text)
    if m:
        d, mon, y, hh, mm, ap = m.groups()
        h = int(hh) % 12 + (12 if ap and ap.lower() == "p" else 0) if hh else 0
        return datetime(int(y), MONTHS[mon.lower()[:3]], int(d), h, int(mm or 0))
    m = DATE_NUM.search(text)
    if m:
        d, mo, y, hh, mm, ap = m.groups()
        h = int(hh or 0)
        if ap:
            h = h % 12 + (12 if ap.lower() == "p" else 0)
        try:
            return datetime(int(y), int(mo), int(d), h, int(mm or 0))
        except ValueError:
            return None
    return None


def _years(text: str) -> int | None:
    m = re.search(r"(?:last|past|preceding)\s+(?:-?(\d+)-?|(\w+))\s+(?:\(\d+\)\s+)?(?:completed\s+)?(?:financial\s+)?years", text, re.I)
    if not m:
        return None
    return int(m.group(1)) if m.group(1) else WORDS.get((m.group(2) or "").lower())


# Each finder reads one statement (a sentence, or a table row with its label) and returns (value, shown) or None.
def f_turnover(s):
    if not re.search(r"turnover", s, re.I) or re.search(r"\bnet worth\b", s, re.I):
        return None
    m = MONEY.search(s[re.search(r"turnover", s, re.I).start():])
    if not m:
        return None
    v = lakh(*m.groups())
    return v, inr(v * 1e5)


def _relaxation(who: str):
    def f(s):
        if not re.search(r"turnover|experience", s, re.I) or not re.search(f"(?:{who})", s, re.I):
            return None
        if re.search(r"\bEMD\b|earnest money|bid security", s, re.I) and not re.search(r"turnover", s, re.I):
            return None
        m = re.search(rf"\(?\s*[^()]*(?:{who})[^()]*?(?:Rs\.?|INR|₹)\s*[\d,.]+\s*(?:crores?|lakhs?)?\s*\)?", s, re.I)
        if m:
            return "Yes", f"Yes: {m.group(0).strip(' ()')}"
        if re.search(r"relax|exempt", s, re.I):
            return ("No", "No relaxation") if re.search(r"\bno relaxation|not (be )?(eligible|applicable)|shall not", s, re.I) else ("Yes", "Yes")
        return None
    return f


def f_experience(s):
    if not re.search(r"experience|implemented|executed|supplied|completed", s, re.I) or re.search(r"turnover|net profit", s, re.I):
        return None
    y = _years(s) or (lambda m: int(m.group(1)) if m else None)(re.search(r"during the (?:past|last)\s+(\d+)\s+years", s, re.I))
    return (y, f"{y} years") if y else None


def f_emd(s):
    if not re.search(r"\bEMD\b|earnest money|bid security", s, re.I) or re.search(r"exempt|return|refund|forfeit", s.split("|")[-1][:40], re.I):
        return None
    m = MONEY.search(s)
    if not m:
        return None
    rupees = lakh(*m.groups()) * 100000
    return round(rupees), inr(rupees)


def f_validity(s):
    if not re.search(r"\b(bid|offer|proposal|quotation|tender)s?\b", s, re.I):
        return None
    m = re.search(r"valid(?:ity)?\b[^.|]{0,60}?\b(\d{2,3})\s*days|\b(\d{2,3})\s*days\b[^.|]{0,40}valid", s, re.I)
    if not m or re.search(r"after the award|returned within", s, re.I):
        return None
    d = int(m.group(1) or m.group(2))
    return d, f"{d} days"


def f_pbg(s):
    m = re.search(r"(?:performance (?:bank )?guarantee|\bPBG\b|ePBG|performance security)[^.|]{0,150}?(\d+(?:\.\d+)?)\s*%", s, re.I)
    if not m:
        return None
    p = float(m.group(1))
    return p, f"{p:g}%"


def _date(label: str):
    def f(s):
        if not re.search(label, s, re.I):
            return None
        d = when(s[re.search(label, s, re.I).start():])
        return (d, d.strftime("%d %b %Y, %H:%M")) if d else None
    return f


FINDERS = {"min_avg_turnover": f_turnover, "mse_relaxation": _relaxation(r"\bMSEs?\b|MSME|micro and small"),
           "startup_relaxation": _relaxation(r"start-?ups?"), "past_experience_years": f_experience, "emd_amount": f_emd,
           "offer_validity_days": f_validity, "epbg_percent": f_pbg,
           "bid_end": _date(r"last date (?:of|for) (?:the )?submission|closing date|bid end date|due date of submission"),
           "bid_opening": _date(r"(?:bid|technical|eligibility)[^|.]{0,40}opening")}


def gem_value(attr: str, n: dict):
    v = n.get("value")
    if attr in ("bid_end", "bid_opening"):
        d = datetime.fromisoformat(str(v))
        return d, d.strftime("%d %b %Y, %H:%M")
    if attr == "min_avg_turnover":
        return float(v), inr(float(v) * 1e5)
    if attr == "emd_amount":
        return round(float(v)), inr(float(v))
    if attr in ("mse_relaxation", "startup_relaxation"):
        return str(v), str(v)
    if attr == "epbg_percent":
        return float(v), f"{float(v):g}%"
    if attr == "offer_validity_days":
        return int(v), f"{int(v)} days"
    if attr == "past_experience_years":
        return int(v), f"{int(v)} years"
    return v, str(v)


def same(attr: str, a, b) -> bool:
    if attr in ("bid_end", "bid_opening"):
        return a.date() == b.date() and (b.hour == 0 and b.minute == 0 or (a.hour, a.minute) == (b.hour, b.minute))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-6 * max(1, abs(a))
    return a == b


def statements(units: list[Unit]):
    """Sentences of text units, and whole rows of table units (label and value cells together)."""
    for u in units:
        if u.table_id:
            yield u, u.text
        else:
            for s in _sentences(u.text) or [u.text]:
                yield u, s


def _source(u: Unit, quote: str, ver: str, vid: str) -> dict:
    return {"document_version_id": vid, "page": u.page, "bbox": u.bbox, "block_id": u.block_id, "table_id": u.table_id,
            "row": u.row, "quote": quote, "verification": ver, "source_url": None}


def reconcile(gem_items: list[dict], others: list[tuple[str, list[Unit], dict, object]], tender_id: str) -> tuple[list[dict], list[dict]]:
    """gem_items: requirement items from gem_fields; others: (version id, units, page text, region_text) per document.
    Returns (conflict records, checks). A check is one fact: the GeM value and every statement found elsewhere."""
    conflicts, checks = [], []
    gem = {i["attribute"][4:]: i for i in gem_items if (i.get("attribute") or "").startswith("gem.") and i.get("normalized")}
    for attr, finder in FINDERS.items():
        g = gem.get(attr)
        if not g or g["normalized"].get("value") in (None, ""):
            continue
        gv, gshown = gem_value(attr, g["normalized"])
        found, seen = [], set()
        for vid, us, texts, region in others:
            for u, s in statements(us):
                r = finder(s)
                if not r:
                    continue
                quote = s if not u.table_id else u.text
                ver = verify_on_page(quote, u, texts, region)
                if ver == "unverified":
                    continue
                k = (vid, u.uid, str(r[0]))
                if k in seen:
                    continue
                seen.add(k)
                found.append({"value": r[0], "shown": r[1], "agrees": same(attr, gv, r[0]), "source": _source(u, quote, ver, vid)})
        checks.append({"attribute": attr, "label": LABEL[attr], "gem": gshown, "found": len(found),
                       "agree": sum(f["agrees"] for f in found), "differ": sum(not f["agrees"] for f in found)})
        differ = [f for f in found if not f["agrees"]]
        if not differ:
            continue
        values, shown = [{"value": f"{gshown} (GeM bid)", "source": g["sources"][0]}], {gshown}
        for f in differ:
            if f["shown"] not in shown:
                shown.add(f["shown"])
                values.append({"value": f["shown"], "source": f["source"]})
        conflicts.append({"conflict_id": str(uuid.uuid4()), "tender_id": tender_id, "attribute": f"gem.{attr}",
                          "severity": SEVERITY[attr], "values": values, "status": "open",
                          "resolution": None})
    return conflicts, checks
