"""P7 (contract 1.13.0, decision D-014): feedback triage into a regression set, intelligence packs whose gate must
pass on the current set before activation, the active pack attached to every job, and rollback (FR-43, FR-45)."""
from conftest import login, make_org, pdf_bytes, worker_client
from helpers import cdr, requirement, submit
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender


def review(c, rid, action, **kw):
    rv = next(x for x in c.get(f"/api/v1/tenders/{kw.pop('tid')}/reviews").json() if x["requirement_id"] == rid)["row_version"]
    r = c.post("/api/v1/reviews", json={"target_id": rid, "action": action, **kw}, headers={"If-Match": str(rv)})
    assert r.status_code == 201, r.text
    return r.json()


def lease(app, org, job_type):
    w = worker_client(app, org["worker_token"])
    r = w.post("/api/v1/worker/jobs/lease", json={"worker_id": "t", "capabilities": [job_type]})
    assert r.status_code == 200, r.status_code
    return r.json()


def gate_for(app, org, job, failed=0):
    cases = job["input"]["options"]["cases"]
    g = {"passed": len(cases) - failed, "failed": failed, "total": len(cases), "case_ids": sorted(c["case_id"] for c in cases), "cases": []}
    return submit_result(app, org, job, {"_metrics": {"gate": g}})


def submit_result(app, org, job, output):
    import time
    from worker.hub_http import HttpHub
    body = HttpHub("http://x", "t").build_result(job["job_id"], job["attempt"], "succeeded", output, None,
                                                 {"worker_id": "w", "started_at": time.time(), "finished_at": time.time()})
    r = worker_client(app, org["worker_token"]).post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body)
    assert r.status_code == 202, r.text


def test_triage_regression_set_packs_gate_and_rollback(app, owner):
    org = make_org(owner, {"desk": ["bid_desk"], "steward": ["ai_steward"], "mgr": ["manager"]},
                   worker_caps=("parse_document", "reconcile_requirements", "evaluate_pack"))
    desk, steward, mgr = (login(app, org["users"][k]) for k in ("desk", "steward", "mgr"))
    tid = new_tender(desk)["tender_id"]
    vid = upload(desk, tid, pdf_bytes(f"{tid}-rfp")).json()["document_version_id"]
    keep = requirement(tid, vid, "Cookie banner manager", page=4, category="technical", modality="unknown")
    junk = requirement(tid, vid, "Bank of Baroda, Baroda Corporate Centre", page=1, category="other", modality="unknown")
    submit(app, org, {"canonical_document": cdr(vid), "requirements": [keep, junk]}, "parse_document")
    review(desk, keep["requirement_id"], "correct", tid=tid, after={"value": "mandatory"}, reason_code="wrong_category")
    review(desk, junk["requirement_id"], "reject", tid=tid, reason_code="false_item")

    # Triage: corrections listed with counts; kept ones become regression cases
    assert desk.get("/api/v1/feedback").status_code == 403
    fb = steward.get("/api/v1/feedback").json()
    assert fb["by_reason"] == {"wrong_category": 1, "false_item": 1} and len(fb["items"]) == 2
    by = {f["target_id"]: f for f in fb["items"]}
    t1 = steward.post(f"/api/v1/feedback/{by[junk['requirement_id']]['feedback_id']}/triage", json={"state": "regression"}).json()
    t2 = mgr.post(f"/api/v1/feedback/{by[keep['requirement_id']]['feedback_id']}/triage",
                  json={"state": "regression", "expected": {"present": True, "category": "technical"}}).json()
    cases = {c["case_id"]: c for c in steward.get("/api/v1/regression-cases").json()}
    assert cases[t1["case_id"]]["expected"] == {"present": False} and cases[t2["case_id"]]["quote"] == "Cookie banner manager"

    # Packs: invalid settings refused; no activation without a current, passing gate
    assert steward.post("/api/v1/packs", json={"version": "1.0.0", "settings": {"colour": "red"}}).status_code == 422
    assert mgr.post("/api/v1/packs", json={"version": "1.0.0", "settings": {}}).status_code == 403
    a = steward.post("/api/v1/packs", json={"version": "1.0.0", "settings": {"table_row_min_words": 3}, "notes": "Short feature rows"}).json()
    assert steward.post(f"/api/v1/packs/{a['pack_id']}/activate").status_code == 409                # not evaluated
    assert steward.post(f"/api/v1/packs/{a['pack_id']}/evaluate").status_code == 202
    job = lease(app, org, "evaluate_pack")
    assert job["input"]["options"]["pack"] == {"table_row_min_words": 3} and len(job["input"]["options"]["cases"]) == 2
    gate_for(app, org, job)
    assert steward.post(f"/api/v1/packs/{a['pack_id']}/activate").json()["state"] == "active"

    # Every new job carries the active pack and its version
    desk.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "reconcile_requirements"})
    j = lease(app, org, "reconcile_requirements")
    assert j["pack_version"] == "1.0.0" and j["input"]["options"]["pack"] == {"table_row_min_words": 3}

    # A pack whose gate fails cannot be activated; a passing one replaces 1.0.0, which a rollback restores
    b = steward.post("/api/v1/packs", json={"version": "1.1.0", "settings": {"table_row_min_words": 8}}).json()
    steward.post(f"/api/v1/packs/{b['pack_id']}/evaluate")
    gate_for(app, org, lease(app, org, "evaluate_pack"), failed=1)
    r = steward.post(f"/api/v1/packs/{b['pack_id']}/activate")
    assert r.status_code == 409 and "1 of 2" in r.json()["title"]
    c2 = steward.post("/api/v1/packs", json={"version": "1.2.0", "settings": {"table_row_min_words": 3, "number_words": False}}).json()
    steward.post(f"/api/v1/packs/{c2['pack_id']}/evaluate")
    gate_for(app, org, lease(app, org, "evaluate_pack"))
    assert steward.post(f"/api/v1/packs/{c2['pack_id']}/activate").json()["state"] == "active"
    states = {p["version"]: p["state"] for p in steward.get("/api/v1/packs").json()}
    assert states == {"1.0.0": "retired", "1.1.0": "draft", "1.2.0": "active"}
    assert steward.post("/api/v1/packs/rollback").json()["version"] == "1.0.0"
    desk.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "reconcile_requirements"})
    assert lease(app, org, "reconcile_requirements")["pack_version"] == "1.0.0"

    # A new case makes every gate out of date; dismissing a case removes it from the set
    steward.post(f"/api/v1/feedback/{by[junk['requirement_id']]['feedback_id']}/triage", json={"state": "dismissed"})
    assert len(steward.get("/api/v1/regression-cases").json()) == 1
    assert not next(p for p in steward.get("/api/v1/packs").json() if p["version"] == "1.2.0")["gate_current"]
