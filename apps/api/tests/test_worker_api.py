"""Job service and worker API, including the real mock worker against the real API."""
import json
import time

from sqlalchemy import text

from conftest import ROOT, login, pdf_bytes, worker_client
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender


def setup_job(app, org):
    c = login(app, org["users"]["desk"])
    t = new_tender(c)
    v = upload(c, t["tender_id"], pdf_bytes(str(time.time()))).json()
    return c, t, v


def lease(w):
    return w.post("/api/v1/worker/jobs/lease", json={"worker_id": "x", "capabilities": ["parse_document"]})


def test_mock_worker_end_to_end(app, org_a, contracts):
    from mock_worker.__main__ import make_handler, validator
    from worker.hub_http import HttpHub
    from worker.runtime import Worker
    c, t, v = setup_job(app, org_a)
    w = worker_client(app, org_a["worker_token"])
    w.base_url = w.base_url.join("/api/v1/worker")
    hub = HttpHub("http://testserver", org_a["worker_token"])
    hub.c = w
    runner = Worker(hub, org_a["worker_name"], {"parse_document": make_handler(hub, validator())}, heartbeat_s=30)
    assert runner.run_once() == "succeeded"
    reqs = c.get(f"/api/v1/tenders/{t['tender_id']}/requirements").json()
    assert len(reqs) == 1 and reqs[0]["sources"][0]["document_version_id"] == v["document_version_id"]
    assert contracts.errors("extracted-requirement", reqs[0]) == []
    cdr = c.get(f"/api/v1/document-versions/{v['document_version_id']}/canonical").json()
    assert contracts.errors("canonical-document", cdr) == []
    assert c.get(f"/api/v1/tenders/{t['tender_id']}").json()["state"] == "analysis_ready"


def _result(job, outcome="succeeded", **extra):
    from mock_worker.__main__ import fixture_output
    from worker.hub_http import HttpHub
    out = fixture_output(job) if outcome == "succeeded" else {}
    return HttpHub("http://x", "t").build_result(job["job_id"], job["attempt"], outcome, out,
                                                 extra.get("error"), {"worker_id": "w", "started_at": time.time(), "finished_at": time.time()})


def test_lease_contract_and_duplicate_result_is_safe(app, org_a, contracts):
    setup_job(app, org_a)
    w = worker_client(app, org_a["worker_token"])
    job = lease(w).json()
    assert contracts.errors("processing-job", job) == [] and job["state"] == "leased" and job["attempt"] == 1
    body = _result(job)
    first = w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body)
    second = w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body)
    assert first.status_code == 202 and second.status_code == 202 and second.json()["replayed"] is True


def test_invalid_result_rejected_with_stable_code(app, org_a):
    setup_job(app, org_a)
    w = worker_client(app, org_a["worker_token"])
    job = lease(w).json()
    body = _result(job)
    body["requirements"][0]["modality"] = "probably"
    r = w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body)
    assert r.status_code == 422 and r.json()["code"] == "E_SCHEMA_INVALID"
    body = _result(job)
    body["requirements"][0]["sources"][0]["document_version_id"] = "00000000-0000-4000-8000-000000000000"
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body).json()["code"] == "E_SCHEMA_INVALID"


def test_lease_expiry_requeues_and_stale_attempt_is_rejected(app, org_a, owner):
    setup_job(app, org_a)
    w = worker_client(app, org_a["worker_token"])
    job = lease(w).json()
    with owner.begin() as c:
        c.execute(text("UPDATE job SET lease_expires_at = now() - interval '1 second' WHERE id = :i"), {"i": job["job_id"]})
    hb = {"job_id": job["job_id"], "state": "running", "stage": "parse", "progress": 0.1, "updated_at": "2026-11-03T10:00:00Z"}
    # Back from sleep before anyone swept the lease: the same worker keeps its job (4 Dec 2026).
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/heartbeat", json=hb).status_code == 204
    with owner.begin() as c:
        c.execute(text("UPDATE job SET lease_expires_at = now() - interval '1 second' WHERE id = :i"), {"i": job["job_id"]})
        assert c.execute(text("SELECT attempt FROM job WHERE id = :i"), {"i": job["job_id"]}).scalar() == 1
    again = lease(w).json()                       # a lease call sweeps the expired job first, then hands it out again
    assert again["job_id"] == job["job_id"] and again["attempt"] == 2
    stale = w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job))
    assert stale.status_code == 409
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(again)).status_code == 202


def test_retryable_failure_requeues_until_three_attempts(app, org_a):
    setup_job(app, org_a)
    w = worker_client(app, org_a["worker_token"])
    states = []
    for _ in range(3):
        job = lease(w).json()
        r = w.post(f"/api/v1/worker/jobs/{job['job_id']}/result",
                   json=_result(job, "failed", error={"code": "E_LLM_UNAVAILABLE", "retryable": True}))
        states.append(r.json()["state"])
    assert states == ["queued", "queued", "failed"]
    assert lease(w).status_code == 204


def test_start_job_is_idempotent(app, org_a, contracts):
    c, t, v = setup_job(app, org_a)
    h = {"Idempotency-Key": "extract-" + t["tender_id"]}
    body = {"job_type": "extract_requirements", "document_version_ids": [v["document_version_id"]]}
    a = c.post(f"/api/v1/tenders/{t['tender_id']}/jobs", json=body, headers=h)
    b = c.post(f"/api/v1/tenders/{t['tender_id']}/jobs", json=body, headers=h)
    assert a.status_code == b.status_code == 202 and a.json()["job_id"] == b.json()["job_id"]
    assert contracts.errors("processing-job", a.json()) == []
    assert c.post(f"/api/v1/tenders/{t['tender_id']}/jobs", json={"job_type": "nonsense"}).json()["code"] == "E_VALIDATION"


def test_worker_token_required(app):
    from fastapi.testclient import TestClient
    r = TestClient(app).post("/api/v1/worker/jobs/lease", json={"worker_id": "x", "capabilities": []})
    assert r.status_code == 401
    r = worker_client(app, "not-a-token").post("/api/v1/worker/jobs/lease", json={"worker_id": "x", "capabilities": []})
    assert r.status_code == 401


def content(w, vid):
    return w.get(f"/api/v1/worker/document-versions/{vid}/content")


def test_worker_downloads_only_documents_of_its_current_lease(app, org_a, org_b):
    """Contract 1.1.0, decision D-001."""
    c, t, v = setup_job(app, org_a)
    w = worker_client(app, org_a["worker_token"])
    vid = v["document_version_id"]
    r = content(w, vid)
    assert r.status_code == 410 and r.json()["code"] == "E_LEASE_EXPIRED"          # queued, not leased yet
    job = lease(w).json()
    r = content(w, vid)
    assert r.status_code == 200 and r.content == c.get(f"/api/v1/document-versions/{vid}/content").content
    assert r.headers["x-content-sha256"] == v["sha256"]
    other = worker_client(app, org_b["worker_token"])
    assert content(other, vid).json()["code"] == "E_NOT_FOUND"                     # other organisation
    assert content(w, "00000000-0000-4000-8000-000000000000").status_code == 404   # unknown
    assert content(w, "not-a-uuid").status_code == 404
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job)).status_code == 202
    assert content(w, vid).status_code == 410                                       # lease released


def test_worker_download_needs_worker_token(app, org_a):
    from fastapi.testclient import TestClient
    _, _, v = setup_job(app, org_a)
    assert TestClient(app).get(f"/api/v1/worker/document-versions/{v['document_version_id']}/content").status_code == 401


def test_coverage_summary_after_parse(app, org_a):
    from mock_worker.__main__ import make_handler, validator
    from worker.hub_http import HttpHub
    from worker.runtime import Worker
    c, t, v = setup_job(app, org_a)
    vid = v["document_version_id"]
    assert c.get(f"/api/v1/document-versions/{vid}/coverage").json()["code"] == "E_NOT_FOUND"      # not parsed yet
    w = worker_client(app, org_a["worker_token"])
    w.base_url = w.base_url.join("/api/v1/worker")
    hub = HttpHub("http://testserver", org_a["worker_token"])
    hub.c = w
    assert Worker(hub, org_a["worker_name"], {"parse_document": make_handler(hub, validator())}, heartbeat_s=30).run_once() == "succeeded"
    cov = c.get(f"/api/v1/document-versions/{vid}/coverage").json()
    assert {"pages_total", "pages_ok", "failed_pages", "no_text_pages", "fallback_pages", "ocr_pages"} <= cov.keys()
    assert cov["document_version_id"] == vid and cov["no_text_pages"] == [] and cov["parser"]["name"]


def test_finished_job_shows_done_stage(app, org_a):
    c, t, v = setup_job(app, org_a)
    w = worker_client(app, org_a["worker_token"])
    job = lease(w).json()
    hb = {"job_id": job["job_id"], "state": "running", "stage": "download", "progress": 0.1, "updated_at": "2026-11-10T10:00:00Z"}
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/heartbeat", json=hb).status_code == 204
    w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job))
    s = c.get(f"/api/v1/tenders/{t['tender_id']}/jobs").json()[0]
    assert (s["state"], s["stage"], s["progress"]) == ("succeeded", "done", 1.0)
    # D-008: the portal shows how long the job took.
    assert s["job_type"] == "parse_document" and s["document_version_ids"] == [v["document_version_id"]]
    assert s["created_at"] <= s["started_at"] <= s["finished_at"]


def test_reparse_supersedes_earlier_requirements(app, org_a):
    c, t, v = setup_job(app, org_a)
    w = worker_client(app, org_a["worker_token"])
    first = lease(w).json()
    assert w.post(f"/api/v1/worker/jobs/{first['job_id']}/result", json=_result(first)).status_code == 202
    old = {r["requirement_id"] for r in c.get(f"/api/v1/tenders/{t['tender_id']}/requirements").json()}
    again = c.post(f"/api/v1/tenders/{t['tender_id']}/jobs", headers={"Idempotency-Key": "reparse-" + v["document_version_id"]},
                   json={"job_type": "parse_document", "document_version_ids": [v["document_version_id"]]}).json()
    job = lease(w).json()
    assert job["job_id"] == again["job_id"]
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job)).status_code == 202
    now = c.get(f"/api/v1/tenders/{t['tender_id']}/requirements").json()
    assert len(now) == len(old) and not ({r["requirement_id"] for r in now} & old)       # replaced, not duplicated


def test_outline_after_parse(app, org_a):
    from mock_worker.__main__ import make_handler, validator
    from worker.hub_http import HttpHub
    from worker.runtime import Worker
    c, t, v = setup_job(app, org_a)
    vid = v["document_version_id"]
    assert c.get(f"/api/v1/document-versions/{vid}/outline").json()["code"] == "E_NOT_FOUND"            # not parsed yet
    w = worker_client(app, org_a["worker_token"])
    w.base_url = w.base_url.join("/api/v1/worker")
    hub = HttpHub("http://testserver", org_a["worker_token"])
    hub.c = w
    assert Worker(hub, org_a["worker_name"], {"parse_document": make_handler(hub, validator())}, heartbeat_s=30).run_once() == "succeeded"
    out = c.get(f"/api/v1/document-versions/{vid}/outline").json()
    assert out == [{"title": "Table A - Technical and Functional Compliance Criteria", "level": 1, "page": 27, "block_id": "b-27-1"}]


def test_extract_job_reads_stored_parse_and_records_found_by(app, org_a, org_b, contracts):
    """Contract 1.5.0, decision D-005: lease-bound read of a stored parse; the merged set supersedes rule-only items."""
    import uuid
    from mock_worker.__main__ import make_handler, validator
    from worker.hub_http import HttpHub
    from worker.runtime import Worker
    c, t, v = setup_job(app, org_a)
    vid, tid = v["document_version_id"], t["tender_id"]
    w = worker_client(app, org_a["worker_token"])
    canonical = lambda cl, x=vid: cl.get(f"/api/v1/worker/document-versions/{x}/canonical")      # noqa: E731
    wl = worker_client(app, org_a["worker_token"])
    wl.base_url = wl.base_url.join("/api/v1/worker")
    hub = HttpHub("http://testserver", org_a["worker_token"])
    hub.c = wl
    assert Worker(hub, org_a["worker_name"], {"parse_document": make_handler(hub, validator())}, heartbeat_s=30).run_once() == "succeeded"
    before = c.get(f"/api/v1/tenders/{tid}/requirements").json()
    assert before and before[0]["found_by"] == ["rules", "model"]                            # the contract example, via the mock

    r = c.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "extract_requirements", "document_version_ids": [vid]})
    assert r.status_code == 202
    assert canonical(w).status_code == 410                                                    # queued, not leased
    job = w.post("/api/v1/worker/jobs/lease", json={"worker_id": "x", "capabilities": ["extract_requirements"]}).json()
    assert job["job_type"] == "extract_requirements"
    got = canonical(w)
    assert got.status_code == 200 and got.json() == c.get(f"/api/v1/document-versions/{vid}/canonical").json()
    assert canonical(worker_client(app, org_b["worker_token"])).status_code == 404            # other organisation
    assert canonical(w, "00000000-0000-4000-8000-000000000000").status_code == 404

    item = {k: v for k, v in before[0].items() if k != "review_status"}
    item.update(requirement_id=str(uuid.uuid4()), found_by=["model"], review_status="pending")
    assert contracts.errors("extracted-requirement", item) == []
    body = HttpHub("http://x", "t").build_result(job["job_id"], job["attempt"], "succeeded", {"requirements": [item], "_run_id": str(uuid.uuid4())},
                                                 None, {"worker_id": "w", "started_at": time.time(), "finished_at": time.time()})
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body).status_code == 202
    after = c.get(f"/api/v1/tenders/{tid}/requirements").json()
    assert [(r["requirement_id"], r["found_by"]) for r in after] == [(item["requirement_id"], ["model"])]
    assert canonical(w).status_code == 410                                                    # lease released
