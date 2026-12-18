"""P4-03 (D-007): re-apply the rules, the validation chain and the merge to stored model answers, and build the checklist.

No model is called. Inputs are the stored parse (canonical document) and the model pass checkpoint of an earlier job,
exported from the hub database, plus the PDF (outside the repository). Writes counts only to
experiments/results/P4-03/<timestamp>/summary.json; the item sample and checklist (tender text) go to sample_*.json,
which git ignores. Optionally seeds the worker's answer cache so the next model job on the same document reuses them.

  python experiments/p4_03_replay.py --cdr cdr.json --pdf RFP.pdf --checkpoint ckpt.json [--gem-cdr g.json --gem-pdf g.pdf]
         [--seed-cache DIR] [--sample 40]
"""
import argparse
import datetime as dt
import json
import random
import re
import sys
import uuid
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "intelligence"))
import pdfplumber  # noqa: E402

from aiengine import extract as model_pass  # noqa: E402
from aiengine.windows import units, windows  # noqa: E402
from docintel import checklist, gem_fields, obligations  # noqa: E402
from docintel.pipeline import page_texts  # noqa: E402
from worker.__main__ import region_reader  # noqa: E402

OBLIGATION = re.compile(r"\b(shall|must|required|mandatory|should|has to|have to|need to|responsible)\b", re.I)


def load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def describe(items: list[dict]) -> dict:
    by = Counter("+".join(i.get("found_by") or ["rules"]) for i in items)
    out = {"items": len(items), "by_found_by": dict(by), "by_modality": dict(Counter(i["modality"] for i in items)),
           "with_lead_in": sum(len(i["sources"]) > 1 for i in items), "disqualifying": sum(i["disqualifying"] for i in items)}
    for fb in by:
        grp = [i for i in items if "+".join(i.get("found_by") or ["rules"]) == fb]
        out[fb] = {"items": len(grp), "mandatory": sum(i["modality"] == "mandatory" for i in grp),
                   "informational": sum(i["modality"] == "informational" for i in grp),
                   "unknown": sum(i["modality"] == "unknown" for i in grp),
                   "with_obligation_word_in_text": sum(bool(OBLIGATION.search(i["text"])) for i in grp),
                   "with_lead_in": sum(len(i["sources"]) > 1 for i in grp)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cdr", required=True)
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--checkpoint", required=True, help="the model job's checkpoint: {version id: {window: answer}}")
    ap.add_argument("--gem-cdr")
    ap.add_argument("--gem-pdf")
    ap.add_argument("--seed-cache")
    ap.add_argument("--model", default=model_pass.MODEL)
    ap.add_argument("--sample", type=int, default=40)
    a = ap.parse_args(argv)

    cdr = load(a.cdr)
    vid = cdr["document_version_id"]
    state = load(a.checkpoint)
    raw = state.get(vid) or state
    tid, run = str(uuid.uuid4()), str(uuid.uuid4())
    texts = page_texts(Path(a.pdf))
    scores = {p["page"]: p["quality"]["score"] for p in cdr["pages"]}
    with pdfplumber.open(a.pdf) as doc:
        region = region_reader(doc)
        rules, rstats = obligations.extract(cdr, texts, tid, run, region_text=region)
        wins = windows(units(cdr))
        if len(raw) != len(wins):
            raise SystemExit(f"checkpoint has {len(raw)} windows, the parse gives {len(wins)}: not the same document or code")
        accepted, vstats = model_pass.validate(raw, wins, texts, region, scores)
        items, mstats = model_pass.merge(rules, accepted, tid, vid, run)
        chk, cstats = checklist.extract(cdr, texts, tid, run, region_text=region)
    gem_chk, gstats = [], {}
    if a.gem_cdr and a.gem_pdf:
        gcdr = load(a.gem_cdr)
        gtexts = page_texts(Path(a.gem_pdf))
        gem = gem_fields.extract(gcdr, gtexts, tid, run)
        with pdfplumber.open(a.gem_pdf) as gdoc:
            gem_chk, gstats = checklist.extract(gcdr, gtexts, tid, run, region_text=region_reader(gdoc), gem_items=gem)

    seeded = 0
    if a.seed_cache:
        cache = model_pass.AnswerCache(a.seed_cache)
        for i, w in enumerate(wins):
            ans = raw.get(str(i))
            if ans and ans["stats"].get("valid_json", False) and not ans["stats"].get("error"):
                cache.put(model_pass.answer_key(a.model, w), ans)
                seeded += 1

    out = Path("experiments/results/P4-03") / dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True, exist_ok=True)
    summary = {"document_version_id": vid, "windows": len(wins), "rules": rstats, "validate": vstats, "merge": mstats,
               "after": describe(items), "checklist": {**cstats, "items": len(chk), "gem": gstats, "gem_items": len(gem_chk)},
               "seeded_cache_windows": seeded,
               "components": {"obligations": obligations.VERSION, "model_pass": model_pass.VERSION, "checklist": checklist.VERSION}}
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    rnd = random.Random(42)
    sample = rnd.sample(items, min(a.sample, len(items)))
    (out / "sample_items.json").write_text(json.dumps([{"found_by": i.get("found_by"), "modality": i["modality"], "category": i["category"],
                                                       "page": i["sources"][0]["page"], "text": i["text"]} for i in sample],
                                                     indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "sample_checklist.json").write_text(json.dumps(chk + gem_chk, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary["after"], indent=1))
    print(json.dumps(summary["checklist"], indent=1))
    print("validate:", {k: vstats[k] for k in ("returned", "heading", "running_line", "with_lead_in", "model_mandatory_not_used", "informational")})
    print("written:", out)


if __name__ == "__main__":
    main()
