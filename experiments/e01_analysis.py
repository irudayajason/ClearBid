"""E-01 follow-up on saved CDRs (no re-parsing): word recall with page boilerplate removed, and pages that lost text.

Boilerplate = text-layer lines repeated on more than 20 pages (headers, footers). A parser that drops only
boilerplate loses nothing a bidder needs; a parser that drops body text does.

python experiments/e01_analysis.py <E-01 run dir>
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DOCS, save  # noqa: E402

import pdfplumber  # noqa: E402

TOK = re.compile(r"[A-Za-z0-9]+")
LOSS = 0.5      # a page that lost more than half its body words is a failure


def body_tokens(path, lo, hi):
    with pdfplumber.open(path) as d:
        texts = {n: d.pages[n - 1].extract_text() or "" for n in range(1, len(d.pages) + 1)}
    freq = Counter(l.strip() for t in texts.values() for l in set(t.splitlines()) if l.strip())
    boiler = {l for l, c in freq.items() if c > 20}
    return {n: Counter(TOK.findall(" ".join(l for l in texts[n].splitlines() if l.strip() not in boiler).lower()))
            for n in range(lo, hi + 1)}


def cdr_tokens(cdr):
    per = {}
    for b in cdr["blocks"]:
        per.setdefault(b["page"], Counter()).update(TOK.findall(b["text"].lower()))
    for t in cdr["tables"]:
        for c in t["cells"]:
            per.setdefault(c.get("page") or t["pages"][0], Counter()).update(TOK.findall(c["text"].lower()))
    return per


def main(run: Path):
    out = []
    for f in sorted(run.glob("cdr_*.json")):
        cand, doc, rng = re.match(r"cdr_(.+?)_(.+?-BOB|GEM-SIDBI)_(\d+-\d+)\.json", f.name).groups()
        lo, hi = map(int, rng.split("-"))
        ref = body_tokens(DOCS[doc], lo, hi)
        got = cdr_tokens(json.loads(f.read_text(encoding="utf-8")))
        recalls, lost = [], []
        for n, r in ref.items():
            total = sum(r.values())
            if total < 20:
                continue
            rec = sum((r & got.get(n, Counter())).values()) / total
            recalls.append(rec)
            if rec < LOSS:
                lost.append({"page": n, "body_words": total, "recall": round(rec, 3)})
        out.append({"candidate": cand, "doc": doc, "pages": rng, "body_recall": round(sum(recalls) / len(recalls), 4),
                    "pages_scored": len(recalls), "pages_losing_over_half": lost})
        print(json.dumps(out[-1])[:400])
    save(run / "analysis_body_recall.json", out)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
