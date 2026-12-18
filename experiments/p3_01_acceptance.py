"""P3-01 acceptance run against a live hub and a running real worker (see NEXT_TASK.md / TASK_STATUS.md).

python experiments/p3_01_acceptance.py            # upload the four samples to a new tender, wait, check
python experiments/p3_01_acceptance.py --tender <id>   # re-check an existing tender only

Credentials come from deploy/.env (TIP_DEV_EMAIL, TIP_DEV_PASSWORD). Checks use the CDRs stored in the hub.
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from common import DOCS, ROOT, run_dir, save  # noqa: E402
from e01_parser import marks_check, serials, validator  # noqa: E402

from docintel.pipeline import GUARD_RECALL, TOKEN, body_tokens, page_texts  # noqa: E402

UPLOADS = [("GEM-BOB", "bid_document"), ("GEM-SIDBI", "bid_document"), ("RFP-BOB", "rfp"), ("PREBID-BOB", "prebid_reply")]
GUARDED_PAGES = [4, 5, 6, 70, 80]          # pages Docling lost in E-01


def env():
    vals = {}
    for line in (ROOT / "deploy" / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip()
    return vals


def cdr_page_recall(cdr, path, pages):
    ref = body_tokens(page_texts(path))
    got = {}
    for b in cdr["blocks"]:
        got.setdefault(b["page"], Counter()).update(TOKEN.findall(b["text"].lower()))
    for t in cdr["tables"]:
        for c in t["cells"]:
            got.setdefault(c.get("page") or t["pages"][0], Counter()).update(TOKEN.findall(c["text"].lower()))
    out = {}
    for n in pages:
        total = sum(ref[n].values())
        out[n] = round(sum((ref[n] & got.get(n, Counter())).values()) / total, 3) if total else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tender")
    ap.add_argument("--hub", default=os.environ.get("TIP_HUB_URL", "http://127.0.0.1:8000"))
    a = ap.parse_args()
    e = env()
    c = httpx.Client(base_url=a.hub + "/api/v1", timeout=120)
    assert c.post("/auth/login", json={"email": e["TIP_DEV_EMAIL"], "password": e["TIP_DEV_PASSWORD"]}).status_code == 204
    if a.tender:
        tid = a.tender
    else:
        tid = c.post("/tenders", json={"title": "P3-01 acceptance: BoB DPDP package + SIDBI GeM bid", "portal": "gem"}).json()["tender_id"]
        for doc, dtype in UPLOADS:
            with DOCS[doc].open("rb") as f:
                r = c.post(f"/tenders/{tid}/documents", files={"file": (DOCS[doc].name, f, "application/pdf")}, data={"doc_type": dtype})
            print("upload", doc, r.status_code, flush=True)
    t0 = time.time()
    while True:
        jobs = c.get(f"/tenders/{tid}/jobs").json()
        open_ = [j for j in jobs if j["state"] in ("queued", "leased", "running")]
        if not open_:
            break
        if time.time() - t0 > 1800:
            sys.exit("timed out waiting for the worker")
        print("waiting:", [(j["state"], j["stage"], round(j["progress"], 2)) for j in open_], flush=True)
        time.sleep(10)
    by_name = {d["filename"]: d for d in c.get(f"/tenders/{tid}/documents").json()}
    val = validator()
    results = {"tender_id": tid, "jobs": [(j["state"], j["stage"]) for j in jobs], "documents": {}}
    for doc, _ in UPLOADS:
        d = by_name[DOCS[doc].name]
        vid = d["document_version_id"]
        cov = c.get(f"/document-versions/{vid}/coverage").json()
        cdr_r = c.get(f"/document-versions/{vid}/canonical")
        rec = {"coverage": cov, "cdr_status": cdr_r.status_code}
        if cdr_r.status_code == 200:
            cdr = cdr_r.json()
            rec["schema_errors"] = len(list(val.iter_errors(cdr)))
            rec["parser"] = cdr["parser"]
            rec["every_page_listed"] = [p["page"] for p in cdr["pages"]] == list(range(1, cov["pages_total"] + 1))
            if doc == "RFP-BOB":
                rec["guarded_page_recall"] = cdr_page_recall(cdr, DOCS[doc], GUARDED_PAGES)
                # Each check sees only its own table's pages: on the full document other tables also carry small
                # numbers in their first and last columns (an E-01 check written for pp. 21-33 only).
                on = lambda lo, hi: {**cdr, "tables": [t for t in cdr["tables"] if lo <= min(t["pages"]) and max(t["pages"]) <= hi]}
                found = serials(on(27, 33), 1, 90)
                rec["table_a_serials"] = len(found)
                rec["marks"] = marks_check(on(21, 26))
        results["documents"][doc] = rec
    rfp, sidbi = results["documents"]["RFP-BOB"], results["documents"]["GEM-SIDBI"]
    results["acceptance"] = {
        "1_cdr_stored_for_each": all(r["cdr_status"] == 200 and r.get("schema_errors") == 0 for r in results["documents"].values()),
        "2_every_page_listed": all(r.get("every_page_listed") for r in results["documents"].values()),
        "3_guarded_pages_recall_ge_0.8": all((v or 0) >= GUARD_RECALL for v in rfp.get("guarded_page_recall", {}).values()),
        "4_sidbi_reported_no_text": sidbi["coverage"].get("no_text_pages") == list(range(1, 8)),
        "5_table_a_90_and_marks_100": rfp.get("table_a_serials") == 90 and rfp.get("marks", {}).get("consistent") is True,
    }
    out = run_dir("P3-01", {"hub": a.hub, "uploads": UPLOADS, "guarded_pages": GUARDED_PAGES})
    save(out / "acceptance.json", results)
    print(json.dumps(results["acceptance"], indent=1))
    print(json.dumps({k: {kk: v.get(kk) for kk in ("guarded_page_recall", "table_a_serials", "marks")} for k, v in results["documents"].items()
                      if k == "RFP-BOB"}, indent=1, default=str)[:1500])
    print(out)


if __name__ == "__main__":
    main()
