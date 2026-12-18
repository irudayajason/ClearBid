"""E-01 parser benchmark (T-103). One candidate per process so memory figures do not mix.

python experiments/e01_parser.py --candidate docling-cuda [--out <run dir>] [--full]

Automatic references, used because no human labels exist yet (T-005):
- Table A serials 1-90 (RFP pp.27-33) and evaluation criteria 1-7 (pp.21-26) are printed in the first column.
- Text fidelity: word-token recall and precision against the PDF text layer. The pdfplumber candidate reads
  that same layer, so its fidelity score is biased towards 1 and is not a fair comparison.
- Order: share of consecutive body blocks on a page that do not move upwards (single-column proxy).
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DOCS, Sampler, run_dir, save  # noqa: E402

import pdfplumber  # noqa: E402
from jsonschema import Draft202012Validator  # noqa: E402
from referencing import Registry, Resource  # noqa: E402

from docintel.adapters.base import ParserConfig  # noqa: E402
from docintel.cdr import normalize  # noqa: E402
from docintel.triage import triage  # noqa: E402

RANGES = [("RFP-BOB", (21, 33)), ("RFP-BOB", (76, 80)), ("PREBID-BOB", (1, 5)), ("GEM-BOB", (1, 7))]
TOKEN = re.compile(r"[A-Za-z0-9]+")


def adapter(name):
    if name.startswith("docling"):
        from docintel.adapters.docling_adapter import DoclingAdapter
        return DoclingAdapter(), ParserConfig(device="cuda" if name.endswith("cuda") else "cpu")
    from docintel.adapters.pdfplumber_adapter import PdfplumberAdapter
    return PdfplumberAdapter(), ParserConfig()


def layer_tokens(path, lo, hi):
    with pdfplumber.open(path) as d:
        return {n: Counter(TOKEN.findall((d.pages[n - 1].extract_text() or "").lower())) for n in range(lo, hi + 1)}


def cdr_tokens(cdr):
    per = {}
    for b in cdr["blocks"]:
        per.setdefault(b["page"], Counter()).update(TOKEN.findall(b["text"].lower()))
    for t in cdr["tables"]:
        for c in t["cells"]:
            per.setdefault(c.get("page", t["pages"][0]), Counter()).update(TOKEN.findall(c["text"].lower()))
    return per


def fidelity(ref, got):
    tp = sum((ref & got).values())
    return (tp / max(sum(ref.values()), 1), tp / max(sum(got.values()), 1))


def order_rate(cdr):
    ok = n = 0
    by = {}
    for b in cdr["blocks"]:
        if b["type"] in ("header", "footer") or not b["bbox"]:
            continue
        by.setdefault(b["page"], []).append(b["bbox"][1])
    for tops in by.values():
        for a, b in zip(tops, tops[1:]):
            n += 1
            ok += b >= a - 2
    return ok / n if n else None


def serials(cdr, lo, hi):
    """Distinct integers lo..hi found in column 0 of any table, plus where they came from."""
    found = set()
    for t in cdr["tables"]:
        for c in t["cells"]:
            if c["col"] == 0 and re.fullmatch(r"\d{1,3}", c["text"].strip()):
                v = int(c["text"].strip())
                if lo <= v <= hi:
                    found.add(v)
    return sorted(found)


def marks_check(cdr):
    """Evaluation criteria table (pp.21-26): do the per-criterion max marks sum to the stated total?"""
    rows = {}
    total = None
    for t in cdr["tables"]:
        grid = {}
        for c in t["cells"]:
            grid.setdefault(c["row"], {})[c["col"]] = c["text"].strip()
        for r in grid.values():
            first, last = r.get(0, ""), r.get(max(r), "")
            if re.fullmatch(r"\d", first) and re.fullmatch(r"\d{1,3}", last):
                rows[int(first)] = int(last)
            if first.lower().startswith("total") and re.search(r"\d+", last):
                total = int(re.search(r"\d+", last).group())
    return {"criteria_marks": rows, "stated_total": total, "sum": sum(rows.values()),
            "consistent": total is not None and sum(rows.values()) == total and len(rows) == 7}


def validator():
    reg, sch = Registry(), None
    for p in (Path(__file__).resolve().parents[1] / "contracts" / "schemas").glob("*.json"):
        s = json.loads(p.read_text(encoding="utf-8"))
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        if p.name.startswith("canonical-document"):
            sch = s
    return Draft202012Validator(sch, registry=reg)


def run(candidate, out: Path, full: bool):
    ad, cfg = adapter(candidate)
    val = validator()
    results = []
    jobs = list(RANGES) + ([("RFP-BOB", None)] if full else [])
    for doc, rng in jobs:
        path = DOCS[doc]
        tri = triage(path)
        rec = {"candidate": candidate, "doc": doc, "pages": rng or "all"}
        try:
            with Sampler() as s:
                raw = ad.parse(path, rng, cfg)
            cdr = normalize(raw, path, tri)
        except Exception as e:
            rec.update(error=f"{type(e).__name__}: {e}")
            results.append(rec)
            continue
        lo, hi = rng or (1, len(tri))
        npages = hi - lo + 1
        save(out / f"cdr_{candidate}_{doc}_{lo}-{hi}.json", cdr)
        ref, got = layer_tokens(path, lo, hi), cdr_tokens(cdr)
        fids = [fidelity(ref[n], got.get(n, Counter())) for n in ref if sum(ref[n].values()) > 20]
        long_cells = [c["text"] for t in cdr["tables"] for c in t["cells"] for w in c["text"].split() if len(w) > 28]
        bbs = [b["bbox"] for b in cdr["blocks"] if b["bbox"]]
        pw = {p["page"]: (p["width"], p["height"]) for p in cdr["pages"]}
        inside = [b for b in cdr["blocks"] if b["bbox"] and 0 <= b["bbox"][0] <= b["bbox"][2] <= pw[b["page"]][0] + 1
                  and 0 <= b["bbox"][1] <= b["bbox"][3] <= pw[b["page"]][1] + 1]
        content_pages = {b["page"] for b in cdr["blocks"] if b["text"].strip()} | {p for t in cdr["tables"] for p in t["pages"]}
        errs = list(val.iter_errors(cdr))
        rec.update(resources=s.summary(), seconds_per_page=round(s.seconds / npages, 3),
                   page_coverage=round(len(content_pages & set(range(lo, hi + 1))) / npages, 3),
                   failed_pages=cdr["coverage"]["failed_pages"],
                   token_recall=round(sum(f[0] for f in fids) / len(fids), 4) if fids else None,
                   token_precision=round(sum(f[1] for f in fids) / len(fids), 4) if fids else None,
                   blocks=len(cdr["blocks"]), tables=len(cdr["tables"]),
                   multi_page_tables=sum(len(t["pages"]) > 1 for t in cdr["tables"]),
                   bbox_share=round(len(bbs) / max(len(cdr["blocks"]), 1), 3),
                   bbox_inside_page=round(len(inside) / max(len(bbs), 1), 3),
                   order_rate=round(order_rate(cdr), 4) if order_rate(cdr) is not None else None,
                   merged_word_cells=len(long_cells), merged_word_examples=long_cells[:3],
                   cdr_schema_errors=len(errs), cdr_schema_first_error=errs[0].message[:200] if errs else None)
        if doc == "RFP-BOB" and rng == (21, 33):
            a = serials(cdr, 1, 90)
            rec["table_a_serials_found"] = len(a)
            rec["table_a_missing"] = [i for i in range(1, 91) if i not in a]
            rec["marks"] = marks_check(cdr)
        results.append(rec)
        print(json.dumps({k: rec.get(k) for k in ("doc", "pages", "seconds_per_page", "token_recall", "table_a_serials_found")}), flush=True)
    save(out / f"result_{candidate}.json", results)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True, choices=["pdfplumber", "docling-cpu", "docling-cuda"])
    ap.add_argument("--out")
    ap.add_argument("--full", action="store_true", help="also parse all 214 RFP pages for timing")
    a = ap.parse_args()
    out = Path(a.out) if a.out else run_dir("E-01", {"ranges": RANGES, "candidate": a.candidate, "full": a.full})
    run(a.candidate, out, a.full)
    print(out)
