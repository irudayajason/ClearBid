"""P4-01 smoke run: the real model pass (aiengine.extract) on a page range of a stored parse, outside the job system.

python experiments/p4_01_smoke.py --file RFP-DPDP-29-25.pdf --pages 76-80 [--model gemma4:e4b]

Reads the latest stored CDR for the file through the hub API (dev login from deploy/.env), uses the local PDF
(experiments/common.py SOURCES), runs rules and model on the windows touching the pages, and prints counts and a
sample. Tender text stays local: output goes to experiments/results/P4-01/ (git-ignored). Not an accuracy measure.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import pdfplumber
import httpx

sys.path.insert(0, str(Path(__file__).parent))
from common import SOURCES, run_dir  # noqa: E402

from aiengine import extract as mp  # noqa: E402
from aiengine.llm import OllamaAdapter  # noqa: E402
from aiengine.windows import units, windows  # noqa: E402
from docintel import obligations  # noqa: E402
from docintel.pipeline import page_texts  # noqa: E402
from worker.__main__ import region_reader  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--file", default="RFP-DPDP-29-25.pdf")
ap.add_argument("--pages", default="76-80")
ap.add_argument("--model", default=mp.MODEL)
ap.add_argument("--tender", default="399678d3-ab07-461f-beb5-ab03c73b2d71")
a = ap.parse_args()
lo, hi = (int(x) for x in a.pages.split("-"))

hub = httpx.Client(base_url="http://127.0.0.1:8000/api/v1", timeout=120)
hub.post("/auth/login", json={"email": os.environ["TIP_DEV_EMAIL"], "password": os.environ["TIP_DEV_PASSWORD"]}).raise_for_status()
vid = next(d["document_version_id"] for d in hub.get(f"/tenders/{a.tender}/documents").json() if d["filename"] == a.file)
cdr = hub.get(f"/document-versions/{vid}/canonical").json()
pdf = SOURCES / a.file
texts = page_texts(pdf)
wins = [w for w in windows(units(cdr)) if any(lo <= u.page <= hi for u in w)]
tid, run = "00000000-0000-4000-8000-000000000001", "00000000-0000-4000-8000-000000000002"
with pdfplumber.open(pdf) as doc:
    region = region_reader(doc)
    rule_items, _ = obligations.extract(cdr, texts, tid, run, region_text=region)
    rule_items = [r for r in rule_items if lo <= r["sources"][0]["page"] <= hi]
    llm = OllamaAdapter(a.model)
    t0 = time.time()
    items, st = mp.extract(llm, cdr, texts, tid, run, wins, rule_items, region_text=region)
print(json.dumps({k: v for k, v in st.items()}, indent=1))
print(f"{len(wins)} windows in {time.time() - t0:.0f} s")
for i in items[:60]:
    if lo <= i["sources"][0]["page"] <= hi:
        print(f"p{i['sources'][0]['page']:>3} {'+'.join(i['found_by']):12} {i['category']:12} {i['modality']:10} "
              f"{'DQ ' if i['disqualifying'] else ''}{(i['normalized'] or {}).get('value', '')!s:>5} {i['text'][:110]}")
out = run_dir("P4-01", vars(a))
(out / "calls_smoke.json").write_text(json.dumps({"args": vars(a), "stats": st, "items": items}, indent=1, default=str), encoding="utf-8")
print("saved", out)
