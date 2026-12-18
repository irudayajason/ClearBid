"""P3-03 acceptance on the real GEM-BOB tender: review, reload, history, then re-parse and check carry-over.

python experiments/p3_03_acceptance.py --tender <tender id from P3-02>

The correction made here is a test action on local development data ("acceptance test" in its note).
Criterion 3 (403, 409, 428) is covered by apps/api/tests/test_reviews.py, since the dev organisation has no viewer.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator, FormatChecker

sys.path.insert(0, str(Path(__file__).parent))
from common import DOCS, ROOT, run_dir, save  # noqa: E402
from p3_01_acceptance import env  # noqa: E402

APPROVE = ["gem.bid_end", "gem.organisation"]
CORRECT = ("gem.contract_period", {"value": "5 years 2 days", "note": "acceptance test: wording normalised"}, "other")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tender", required=True)
    a = ap.parse_args()
    e = env()
    c = httpx.Client(base_url="http://127.0.0.1:8000/api/v1", timeout=120)
    assert c.post("/auth/login", json={"email": e["TIP_DEV_EMAIL"], "password": e["TIP_DEV_PASSWORD"]}).status_code == 204
    tid = a.tender
    fb_schema = json.loads((ROOT / "contracts" / "schemas" / "feedback-correction.schema.json").read_text(encoding="utf-8"))
    val = Draft202012Validator(fb_schema, format_checker=FormatChecker())

    def snapshot():
        reqs = {r["attribute"]: r for r in c.get(f"/tenders/{tid}/requirements").json()}
        state = {s["requirement_id"]: s for s in c.get(f"/tenders/{tid}/reviews").json()}
        return reqs, state

    reqs, state = snapshot()
    res = {"tender_id": tid, "reviews": [], "feedback_schema_errors": 0}
    for attr in APPROVE:
        r = reqs[attr]
        resp = c.post("/reviews", json={"target_id": r["requirement_id"], "action": "approve"},
                      headers={"If-Match": str(state[r["requirement_id"]]["row_version"])})
        res["reviews"].append((attr, "approve", resp.status_code))
        res["feedback_schema_errors"] += len(list(val.iter_errors(resp.json())))
    attr, after, reason = CORRECT
    r = reqs[attr]
    resp = c.post("/reviews", json={"target_id": r["requirement_id"], "action": "correct", "after": after, "reason_code": reason},
                  headers={"If-Match": str(state[r["requirement_id"]]["row_version"])})
    res["reviews"].append((attr, "correct", resp.status_code))
    res["feedback_schema_errors"] += len(list(val.iter_errors(resp.json())))

    reqs2, state2 = snapshot()                                     # reload
    corrected = reqs2[attr]
    res["after_reload"] = {
        "corrected_status": state2[corrected["requirement_id"]]["review_status"],
        "reviewed_value": state2[corrected["requirement_id"]]["reviewed_value"],
        "original_normalized_unchanged": corrected["normalized"] == r["normalized"],
        "original_quote_unchanged": corrected["sources"] == r["sources"],
        "history": [(h["action"], h["reviewer_name"]) for h in c.get(f"/requirements/{corrected['requirement_id']}/history").json()],
    }

    # Re-parse the same GEM-BOB version with the real worker; reviewed fields whose quote is unchanged must keep their decision.
    vid = next(d["document_version_id"] for d in c.get(f"/tenders/{tid}/documents").json() if d["filename"] == DOCS["GEM-BOB"].name)
    job = c.post(f"/tenders/{tid}/jobs", headers={"Idempotency-Key": f"p3-03-reparse-{int(time.time())}"},
                 json={"job_type": "parse_document", "document_version_ids": [vid]}).json()
    t0 = time.time()
    while c.get(f"/tenders/{tid}/jobs").json() and any(j["state"] in ("queued", "leased", "running") for j in c.get(f"/tenders/{tid}/jobs").json()):
        if time.time() - t0 > 900:
            sys.exit("timed out waiting for the worker")
        time.sleep(5)
    reqs3, state3 = snapshot()
    res["after_reparse"] = {
        "job": job["job_id"],
        "new_item_ids": all(reqs3[k]["requirement_id"] != reqs2[k]["requirement_id"] for k in APPROVE + [attr]),
        "statuses": {k: state3[reqs3[k]["requirement_id"]]["review_status"] for k in APPROVE + [attr]},
        "corrected_value_kept": state3[reqs3[attr]["requirement_id"]]["reviewed_value"],
        "others_pending": sorted({state3[x["requirement_id"]]["review_status"] for k, x in reqs3.items() if k not in APPROVE + [attr]}),
    }
    ar, rp = res["after_reload"], res["after_reparse"]
    res["acceptance"] = {
        "1_correction_persists_original_kept_history": ar["corrected_status"] == "corrected" and ar["reviewed_value"] == after
        and ar["original_normalized_unchanged"] and ar["original_quote_unchanged"] and ar["history"] == [("correct", ar["history"][0][1])],
        "2_feedback_records_schema_valid": res["feedback_schema_errors"] == 0 and all(s == 201 for _, _, s in res["reviews"]),
        "3_permissions_and_versions": "covered by apps/api/tests/test_reviews.py",
        "4_decisions_carried_over_on_reparse": rp["new_item_ids"] and rp["statuses"] == {"gem.bid_end": "approved", "gem.organisation": "approved",
                                                                                         attr: "corrected"}
        and rp["corrected_value_kept"] == after and rp["others_pending"] == ["pending"],
    }
    out = run_dir("P3-03", {"tender": tid, "approve": APPROVE, "correct": CORRECT[0]})
    save(out / "acceptance.json", res)
    print(json.dumps(res, indent=1, default=str))
    print(out)


if __name__ == "__main__":
    main()
