"""Validation chain (T-205, Document 05 B5) and GeM metadata fallback.

Steps implemented here: quote check (exact, whitespace-normalised, fuzzy 0.95 on OCR pages only), number
check, and the regex fallback for GeM bid metadata used when the LLM output fails validation.
Confidence is computed from these signals, never taken from the model.
"""
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher

from aiengine import pack

FUZZY = 0.95
NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).replace("’", "'").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def check_quote(quote: str, page_text: str, ocr_page: bool = False) -> str:
    """Return the evidence-reference verification value: verbatim, normalized, ocr_fuzzy or unverified."""
    if not quote.strip():
        return "unverified"
    if quote in page_text:
        return "verbatim"
    q, t = _norm(quote), _norm(page_text)
    if q in t:
        return "normalized"
    if ocr_page and len(q) >= 12:
        # Anchor on the longest exact run, then score the aligned window (and small shifts) against the quote.
        n = len(q)
        m = SequenceMatcher(None, t, q, autojunk=False).find_longest_match(0, len(t), 0, n)
        start = m.a - m.b
        best = max((SequenceMatcher(None, q, t[max(s, 0):max(s, 0) + n]).ratio() for s in range(start - 3, start + 4)), default=0)
        if best >= FUZZY:
            return "ocr_fuzzy"
    return "unverified"


_UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
          "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
WORD_NUMBERS = {**{w: i for i, w in enumerate(_UNITS)}, **_TENS, "hundred": 100}
WORD_NUM = re.compile(r"\b(" + "|".join(sorted(_TENS, key=len, reverse=True)) + r")[- ](" + "|".join(_UNITS[1:10]) + r")\b|\b("
                      + "|".join(sorted(WORD_NUMBERS, key=len, reverse=True)) + r")\b", re.I)


def numbers_in(s: str) -> set[Decimal]:
    """Numeric values, compared by value: 7.50 equals 7.5, but 200 never equals 2000. Number words count too
    ("three years" holds 3, "twenty-five" holds 25; KI-32), because tenders often write small numbers in words."""
    out = set()
    for m in NUM.findall(s):
        try:
            out.add(Decimal(m.replace(",", "")).normalize())
        except InvalidOperation:
            pass
    if not pack.get("number_words"):                    # D-014: a pack can switch KI-32 off
        return out
    for m in WORD_NUM.finditer(s):
        if m.group(1):
            out.add(Decimal(_TENS[m.group(1).lower()] + _UNITS.index(m.group(2).lower())))
        else:
            out.add(Decimal(WORD_NUMBERS[m.group(3).lower()]))
    return out


def check_numbers(values: list, quote: str) -> bool:
    """Every number in a normalised value must appear in the quote."""
    have = numbers_in(quote)
    return all(n in have for v in values if v is not None for n in numbers_in(str(v)))


def confidence(verification: str, page_score: float, rule_agrees: bool | None) -> float:
    if verification == "unverified":      # no verified quote means no evidence: nothing can raise it
        return 0.0
    base = {"verbatim": 0.9, "normalized": 0.8, "ocr_fuzzy": 0.55, "human": 1.0}.get(verification, 0.0)
    if rule_agrees is True:
        base += 0.05
    elif rule_agrees is False:
        base -= 0.3
    return round(max(0.0, min(1.0, base * (0.5 + 0.5 * page_score))), 3)


# GeM bid documents share a template; these labels are read in English only.
GEM_FIELDS = {
    "bid_number": r"Bid\s*Number\s*[:/]?\s*(GEM/\d{4}/B/\d+)",
    "bid_end": r"Bid\s*End\s*Date/?Time\s*[:]?\s*(\d{2}-\d{2}-\d{4}\s+\d{2}:\d{2}:\d{2})",
    "bid_opening": r"Bid\s*Opening\s*Date/?Time\D{0,60}?(\d{2}-\d{2}-\d{4}\s+\d{2}:\d{2}:\d{2})",
    "bid_offer_validity_days": r"Bid\s*Offer\s*(?:Validity)?\D{0,40}?(\d+)\s*\(\s*Days\s*\)",
    "min_avg_turnover_lakh": r"Minimum\s*Average\s*Annual\s*Turnover\s*of\s*the\s*(\d+)\s*Lakh",
    "mse_relaxation": r"MSE\s*Relaxation\s*for\s*Years\s*of\s*(Yes|No)\b",
    "emd_amount": r"EMD\s*Amount\s*[:]?\s*([\d,]+)",
    "epbg_percent": r"ePBG\s*Percentage\s*\(%\)\s*[:]?\s*([\d.]+)",
}


def gem_metadata(text: str) -> dict:
    """Regex fallback for GeM metadata. Missing fields are not_stated, never guessed."""
    flat = re.sub(r"\s+", " ", text)
    out = {}
    for k, pat in GEM_FIELDS.items():
        m = re.search(pat, flat, re.I)
        out[k] = m.group(1) if m else "not_stated"
    return out
