"""P3-02 acceptance: GeM metadata items from the real worker, scored against human labels when they exist.

python experiments/p3_02_acceptance.py                # new tender, upload GEM-BOB and GEM-SIDBI, wait, check
python experiments/p3_02_acceptance.py --tender <id>  # re-check only

Labels: eval/labels/BOB-DPDP/0.2.0/gem_metadata.csv, written by a person reading the PDF (never by AI). Rows without
a labeller are refused, so the score cannot silently come from machine output.
"""
import argparse
import csv
import json
import re
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from common import DOCS, ROOT, run_dir, save  # noqa: E402
from p3_01_acceptance import env  # noqa: E402

LABELS = ROOT / "eval" / "labels" / "BOB-DPDP" / "0.2.0" / "gem_metadata.csv"
UPLOADS = [("GEM-BOB", "bid_document"), ("GEM-SIDBI", "bid_document")]


def norm(s: str):
    s = re.sub(r"\s+", " ", (s or "").strip()).lower()
    try:
        return Decimal(s.replace(",", ""))
    except InvalidOperation:
        return s


def shown(item) -> str:
    return "not_stated" if item["modality"] == "not_stated" else item["text"].split(": ", 1)[1]


def matches(label: str, item) -> bool:
    if norm(label) == "not_stated":
        return item["modality"] == "not_stated"
    if item["modality"] == "not_stated":
        return False
    want, got, value = norm(label), norm(shown(item)), (item["normalized"] or {}).get("value")
    if isinstance(want, Decimal):
        return value is not None and Decimal(str(value)) == want
    return want == got or (isinstance(value, str) and want == norm(value))


def load_labels():
    if not LABELS.exists():
        return None, "label file does not exist"
    rows = list(csv.DictReader(LABELS.open(encoding="utf-8")))
    filled = [r for r in rows if (r.get("value") or "").strip()]
    if not filled:
        return None, "label file has no values yet"
    if any(not (r.get("labeller") or "").strip() for r in filled):
        return None, "some labelled rows have no labeller; refusing to score"
    return {r["field"]: r["value"] for r in filled}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tender")
    a = ap.parse_args()
    e = env()
    c = httpx.Client(base_url="http://127.0.0.1:8000/api/v1", timeout=120)
    assert c.post("/auth/login", json={"email": e["TIP_DEV_EMAIL"], "password": e["TIP_DEV_PASSWORD"]}).status_code == 204
    tid = a.tender or c.post("/tenders", json={"title": "P3-02 acceptance: GeM metadata (GEM-BOB, GEM-SIDBI)", "portal": "gem"}).json()["tender_id"]
    if not a.tender:
        for doc, dtype in UPLOADS:
            with DOCS[doc].open("rb") as f:
                print("upload", doc, c.post(f"/tenders/{tid}/documents", files={"file": (DOCS[doc].name, f, "application/pdf")},
                                             data={"doc_type": dtype}).status_code, flush=True)
    t0 = time.time()
    while any(j["state"] in ("queued", "leased", "running") for j in c.get(f"/tenders/{tid}/jobs").json()):
        if time.time() - t0 > 1800:
            sys.exit("timed out waiting for the worker")
        time.sleep(10)
    jobs = c.get(f"/tenders/{tid}/jobs").json()
    docs = {d["document_version_id"]: d["filename"] for d in c.get(f"/tenders/{tid}/documents").json()}
    reqs = c.get(f"/tenders/{tid}/requirements").json()
    gem = [r for r in reqs if (r.get("attribute") or "").startswith("gem.")]
    by_doc = {}
    for r in gem:
        name = docs.get(r["sources"][0]["document_version_id"]) if r["sources"] else "(no source: not_stated)"
        by_doc[name] = by_doc.get(name, 0) + 1
    items = {r["attribute"].removeprefix("gem."): r for r in gem}
    verif = [s["verification"] for r in gem for s in r["sources"]]
    res = {"tender_id": tid, "jobs": [(j["state"], j["stage"]) for j in jobs], "items": len(gem), "items_by_document": by_doc,
           "verification": {v: verif.count(v) for v in sorted(set(verif))},
           "not_stated": sorted(k for k, r in items.items() if r["modality"] == "not_stated"),
           "values": {k: {"shown": shown(r), "normalized": r["normalized"], "confidence": r["confidence"], "needs_review": r["needs_review"],
                          "quote": r["sources"][0]["quote"] if r["sources"] else None,
                          "page": r["sources"][0]["page"] if r["sources"] else None,
                          "bbox": r["sources"][0]["bbox"] if r["sources"] else None} for k, r in items.items()}}
    sidbi = [d for d in c.get(f"/tenders/{tid}/documents").json() if d["filename"] == DOCS["GEM-SIDBI"].name]
    sidbi_cov = c.get(f"/document-versions/{sidbi[0]['document_version_id']}/coverage").json() if sidbi else {}
    labels, why = load_labels()
    if labels:
        res["label_check"] = {f: {"label": v, "extracted": shown(items[f]) if f in items else None, "match": f in items and matches(v, items[f])}
                              for f, v in labels.items()}
        res["label_accuracy"] = f"{sum(x['match'] for x in res['label_check'].values())}/{len(labels)}"
    else:
        res["label_check"] = why
    res["acceptance"] = {
        "1_metadata_items_without_manual_start": len(gem) > 0 and all(s == "succeeded" for s, _ in res["jobs"]),
        # Never a boolean without labels: a message string must not read as a pass.
        "2_matches_human_labels": ((all(x["match"] for x in res["label_check"].values())
                                    and items.get("estimated_value", {}).get("modality") == "not_stated") if labels
                                   else f"NOT CHECKED: {why}"),
        "3_every_quote_verified": bool(verif) and all(v in ("verbatim", "normalized") for v in verif),
        "4_sidbi_invents_nothing": all(name != DOCS["GEM-SIDBI"].name for name in by_doc)
                                   and sidbi_cov.get("no_text_pages") == list(range(1, 8)),
    }
    out = run_dir("P3-02", {"uploads": UPLOADS, "labels": str(LABELS)})
    save(out / "acceptance.json", res)
    print(json.dumps({k: res[k] for k in ("items", "items_by_document", "verification", "not_stated", "acceptance")}, indent=1))
    if labels:
        print("label accuracy", res["label_accuracy"])
    print(out)


if __name__ == "__main__":
    main()
