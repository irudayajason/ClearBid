"""P4-02 (contract 1.6.0, decision D-006): conflicts between documents, the dashboard summary, archived tenders."""
import copy
import time
import uuid

from conftest import ROOT, login, make_org, pdf_bytes, worker_client
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender


def _runner(app, org):
    from mock_worker.__main__ import make_handler, validator
    from worker.hub_http import HttpHub
    from worker.runtime import Worker
    w = worker_client(app, org["worker_token"])
    w.base_url = w.base_url.join("/api/v1/worker")
    hub = HttpHub("http://testserver", org["worker_token"])
    hub.c = w
    return Worker(hub, org["worker_name"], {"parse_document": make_handler(hub, validator())}, heartbeat_s=30)


def _result(job, output):
    from worker.hub_http import HttpHub
    return HttpHub("http://x", "t").build_result(job["job_id"], job["attempt"], "succeeded", output, None,
                                                 {"worker_id": "w", "started_at": time.time(), "finished_at": time.time()})


def _conflict(tid, vids, attr="gem.mse_relaxation", other="Yes: MSE / Start-ups - Rs. 7.50 Crores"):
    import json
    ev = json.loads((ROOT / "contracts" / "examples" / "evidence-reference.example.json").read_text(encoding="utf-8"))
    a, b = copy.deepcopy(ev), copy.deepcopy(ev)
    a["document_version_id"], b["document_version_id"] = vids[0], vids[1]
    return {"conflict_id": str(uuid.uuid4()), "tender_id": tid, "attribute": attr, "severity": "critical",
            "values": [{"value": "No (GeM bid)", "source": a}, {"value": other, "source": b}], "status": "open", "resolution": None}


def test_archive_hides_a_tender_from_lists_and_the_dashboard(app, org_a):
    desk, viewer = login(app, org_a["users"]["desk"]), login(app, org_a["users"]["viewer"])
    t = new_tender(desk)
    tid = t["tender_id"]
    ids = lambda r: [x["tender"]["tender_id"] if "tender" in x else x["tender_id"] for x in r.json()["items"]]   # noqa: E731
    assert tid in ids(desk.get("/api/v1/tenders")) and tid in ids(desk.get("/api/v1/dashboard"))
    assert viewer.post(f"/api/v1/tenders/{tid}/archive", json={"archived": True}).status_code == 403
    r = desk.post(f"/api/v1/tenders/{tid}/archive", json={"archived": True})
    assert r.status_code == 200 and r.json()["archived_at"]
    assert tid not in ids(desk.get("/api/v1/tenders")) and tid not in ids(desk.get("/api/v1/dashboard"))
    assert tid in ids(desk.get("/api/v1/tenders?include_archived=true"))
    assert desk.get(f"/api/v1/tenders/{tid}").status_code == 200                       # still readable by link
    assert desk.post(f"/api/v1/tenders/{tid}/archive", json={"archived": False}).json()["archived_at"] is None
    assert tid in ids(desk.get("/api/v1/tenders"))


def test_check_runs_after_the_last_parse_and_conflicts_supersede_and_resolve(app, owner, contracts):
    org = make_org(owner, {"desk": ["bid_desk"], "viewer": ["viewer"]},
                   worker_caps=("parse_document", "extract_requirements", "reconcile_requirements"))
    desk, viewer = login(app, org["users"]["desk"]), login(app, org["users"]["viewer"])
    t = new_tender(desk)
    tid = t["tender_id"]
    vids = [upload(desk, tid, pdf_bytes(f"{tid}-{n}")).json()["document_version_id"] for n in range(2)]
    run = _runner(app, org)
    assert run.run_once() == "succeeded"
    jobs = lambda: desk.get(f"/api/v1/tenders/{tid}/jobs").json()                     # noqa: E731
    assert len(jobs()) == 2                                                             # one parse still queued: no check yet
    assert run.run_once() == "succeeded"
    assert len(jobs()) == 3 and jobs()[-1]["state"] == "queued"                         # the check, queued by the hub
    assert desk.get(f"/api/v1/tenders/{tid}").json()["state"] == "processing"
    assert desk.get(f"/api/v1/tenders/{tid}/conflict-checks").json() == {"checks": [], "checked_at": None}

    w = worker_client(app, org["worker_token"])
    lease = lambda: w.post("/api/v1/worker/jobs/lease", json={"worker_id": "x", "capabilities": ["reconcile_requirements"]}).json()  # noqa: E731
    job = lease()
    assert job["job_type"] == "reconcile_requirements" and sorted(job["input"]["document_version_ids"]) == sorted(vids)
    assert all(w.get(f"/api/v1/worker/document-versions/{v}/canonical").status_code == 200 for v in vids)
    first = _conflict(tid, vids)
    assert contracts.errors("conflict-record", first) == []
    checks = [{"attribute": "mse_relaxation", "label": "MSE relaxation", "gem": "No", "found": 1, "agree": 0, "differ": 1}]
    out = {"conflicts": [first], "_metrics": {"checks": checks}}
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job, out)).status_code == 202
    assert desk.get(f"/api/v1/tenders/{tid}").json()["state"] == "analysis_ready"
    cs = desk.get(f"/api/v1/tenders/{tid}/conflicts").json()
    assert [c["conflict_id"] for c in cs] == [first["conflict_id"]] and all(contracts.errors("conflict-record", c) == [] for c in cs)
    got = desk.get(f"/api/v1/tenders/{tid}/conflict-checks").json()
    assert got["checks"] == checks and got["checked_at"]

    # Resolving: reviewers only, a note is required, audited.
    url = f"/api/v1/conflicts/{first['conflict_id']}/resolve"
    assert viewer.post(url, json={"resolution": "x"}).status_code == 403
    assert desk.post(url, json={"resolution": "  ", "status": "raised_prebid"}).status_code == 422
    r = desk.post(url, json={"resolution": "Asked in the pre-bid meeting", "status": "raised_prebid"})
    assert r.status_code == 200 and r.json()["status"] == "raised_prebid" and r.json()["resolution"] == "Asked in the pre-bid meeting"

    # A newer check: the same conflict keeps its decision (no duplicate); a new one is added; nothing is deleted.
    assert desk.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "reconcile_requirements", "document_version_ids": vids}).status_code == 202
    job = lease()
    second = _conflict(tid, vids, attr="gem.emd_amount", other="₹50 lakh")
    out = {"conflicts": [_conflict(tid, vids), second], "_metrics": {"checks": checks}}
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job, out)).status_code == 202
    cs = {c["attribute"]: c for c in desk.get(f"/api/v1/tenders/{tid}/conflicts").json()}
    assert cs["gem.mse_relaxation"]["conflict_id"] == first["conflict_id"] and cs["gem.mse_relaxation"]["status"] == "raised_prebid"
    assert cs["gem.emd_amount"]["status"] == "open" and len(cs) == 2

    # The documents changed and the EMD now agrees: the open EMD conflict is superseded; the decided one stays.
    assert desk.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "reconcile_requirements", "document_version_ids": vids}).status_code == 202
    job = lease()
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job, {"conflicts": []})).status_code == 202
    assert [c["attribute"] for c in desk.get(f"/api/v1/tenders/{tid}/conflicts").json()] == ["gem.mse_relaxation"]

    row = next(x for x in desk.get("/api/v1/dashboard").json()["items"] if x["tender"]["tender_id"] == tid)
    assert row["documents"] == 2 and row["parsed"] == 2 and row["conflicts_open"] == 0 and row["requirements"] >= 1
    assert row["by_category"] and row["processing"] is False


def test_gem_dates_fill_empty_tender_dates_but_never_a_persons(app, org_a):
    desk = login(app, org_a["users"]["desk"])
    t = new_tender(desk)
    tid = t["tender_id"]
    vid = upload(desk, tid, pdf_bytes(str(time.time()))).json()["document_version_id"]
    assert _runner(app, org_a).run_once() == "succeeded"
    req = next(r for r in desk.get(f"/api/v1/tenders/{tid}/requirements").json())
    w = worker_client(app, org_a["worker_token"])
    assert desk.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "extract_requirements", "document_version_ids": [vid]}).status_code == 202
    job = w.post("/api/v1/worker/jobs/lease", json={"worker_id": "x", "capabilities": ["extract_requirements"]}).json()
    items = []
    for attr, value in (("gem.bid_end", "2026-07-20T15:00:00"), ("gem.bid_opening", "2026-07-20T15:30:00")):
        x = {k: v for k, v in req.items()}
        x.update(requirement_id=str(uuid.uuid4()), attribute=attr, category="metadata", modality="informational",
                 normalized={"operator": "eq", "value": value, "unit": "IST", "value_max": None, "date_anchor": None})
        items.append(x)
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job, {"requirements": items})).status_code == 202
    got = desk.get(f"/api/v1/tenders/{tid}").json()
    assert got["submission_at"].startswith("2026-07-20T09:30:00") and got["opening_at"].startswith("2026-07-20T10:00:00")   # IST to UTC
