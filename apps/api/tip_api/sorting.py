"""D-018: sort company documents into categories by fixed rules, and find a certificate's expiry date.

A company usually keeps its bid documents in folders ("Financials/2024-25/Balance sheet.pdf"). The folder names,
the file name and, once the PDF is read, the first pages' text are matched against word lists. The file name
counts most, then the folder, then the text. A person can change the category; code never changes it again.
"""
import re
from datetime import date

CATEGORIES = {
    "registration": "Registration and tax",
    "certifications": "Quality and security certificates",
    "financial": "Financial statements",
    "experience": "Work experience",
    "oem": "OEM and partner",
    "product": "Product documents",
    "legal": "Declarations and legal",
    "people": "People and CVs",
    "other": "Other",
}

_W = {
    "registration": r"incorporat|\bcin\b|\bgst|gstin|\bpan\b|pan[-_ ]?card|msme|udyam|nsic|startup|dpiit|shop[-_ ]?(and|&)?[-_ ]?establish|"
                    r"trade[-_ ]?licen|registration[-_ ]?cert|\btan\b|memorandum|articles[-_ ]?of[-_ ]?assoc|\bmoa\b|\baoa\b",
    "certifications": r"\biso\b|iso[-_ ]?\d{4,5}|27001|9001|20000|22301|cmmi|soc[-_ ]?2|pci[-_ ]?dss|cert[-_ ]?in|stqc|ce[-_ ]?mark|bis[-_ ]?cert",
    "financial": r"balance[-_ ]?sheet|profit[-_ ]?(and|&)?[-_ ]?loss|\bp[-_ ]?&?[-_ ]?l\b|audited|turnover|net[-_ ]?worth|\bitr\b|income[-_ ]?tax[-_ ]?return|"
                 r"ca[-_ ]?cert|chartered[-_ ]?account|solvency|financial[-_ ]?statement|annual[-_ ]?report|form[-_ ]?26as|bank[-_ ]?guarantee",
    "experience": r"purchase[-_ ]?order|\bpo\b|work[-_ ]?order|\bwo\b|completion[-_ ]?cert|client[-_ ]?cert|experience|satisfactory|"
                  r"\bloi\b|letter[-_ ]?of[-_ ]?intent|letter[-_ ]?of[-_ ]?award|\bloa\b|contract[-_ ]?agreement|reference[-_ ]?letter|go[-_ ]?live|project[-_ ]?sign",
    "oem": r"\bmaf\b|manufacturer'?s?[-_ ]?authori|\boem\b|partner[-_ ]?cert|authori[sz]ation[-_ ]?letter|reseller|distributor",
    "product": r"datasheet|data[-_ ]?sheet|brochure|spec[-_ ]?sheet|specification|catalog|whitepaper|white[-_ ]?paper|product|technical[-_ ]?doc",
    "legal": r"undertaking|affidavit|declaration|power[-_ ]?of[-_ ]?attorney|\bpoa\b|board[-_ ]?resolution|blacklist|integrity[-_ ]?pact|\bnda\b|"
             r"non[-_ ]?disclosure|self[-_ ]?cert|letter[-_ ]?head|authori[sz]ed[-_ ]?signator",
    "people": r"\bcv\b|resume|curriculum|biodata|employee|staff|manpower|payroll|\bepf\b|\besic\b|team[-_ ]?profile",
}
_RX = {k: re.compile(v, re.I) for k, v in _W.items()}


def classify(filename: str, folder: str | None = None, text: str = "") -> tuple[str, str]:
    """(category, reason). Scores: file name 3, folder 2, text 1 per category; the highest wins."""
    stem = re.sub(r"\.[a-z0-9]{2,5}$", "", filename or "", flags=re.I)
    folder = folder or ""
    head = (text or "")[:3000]
    best, why = ("other", "no rule matched"), 0
    for k, rx in _RX.items():
        s, basis = 0, []
        if rx.search(stem):
            s += 3
            basis.append("file name")
        if folder and rx.search(folder):
            s += 2
            basis.append("folder")
        if head and rx.search(head):
            s += 1
            basis.append("text")
        if s > why:
            best, why = (k, " and ".join(basis)), s
    return best


_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_NEAR = re.compile(r"(valid(?:ity)?|expir\w*|valid\s+(?:till|upto|up\s+to|until|through)|date\s+of\s+expiry)", re.I)
_NUM = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b")
_TXT = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})[,]?\s+(\d{4})\b|\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b")


def _mk(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def valid_to(text: str) -> date | None:
    """The latest date written within 80 characters after 'valid till', 'validity', 'expiry' and the like."""
    found = []
    for m in _NEAR.finditer(text or ""):
        window = text[m.end(): m.end() + 80]
        for d in _NUM.finditer(window):
            v = _mk(int(d[3]), int(d[2]), int(d[1]))           # Indian order: day, month, year
            if v:
                found.append(v)
        for d in _TXT.finditer(window):
            if d[1]:
                mon = _MONTHS.get(d[2][:3].lower())
                v = _mk(int(d[3]), mon, int(d[1])) if mon else None
            else:
                mon = _MONTHS.get(d[4][:3].lower())
                v = _mk(int(d[6]), mon, int(d[5])) if mon else None
            if v:
                found.append(v)
    found = [d for d in found if 2000 <= d.year <= 2100]
    return max(found) if found else None


def cdr_text(cdr: dict, pages: int = 3) -> str:
    return " ".join(b.get("text", "") for b in sorted(cdr.get("blocks", []), key=lambda b: (b.get("page", 0), b.get("order", 0)))
                    if b.get("page", 0) <= pages)[:8000]
