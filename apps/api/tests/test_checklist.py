"""P4-03 (contract 1.7.0, decision D-007): the bid checklist from worker results, its status and owner, and carry-over."""
import copy
import json
import uuid

from conftest import ROOT, login, make_org, pdf_bytes, worker_client
from test_conflicts_dashboard import _result, _runner
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender


def _item(tid, vid, name, group="bid_documents", **kw):
    ex = json.loads((ROOT / "contracts" / "examples" / "checklist-item.example.json").read_text(encoding="utf-8"))
    it = copy.deepcopy(ex)
    it.update(checklist_item_id=str(uuid.uuid4()), tender_id=tid, group=group, name=name, status="pending", owner=None, **kw)
    it["sources"][0]["document_version_id"] = vid
    it.pop("row_version", None)
    it.pop("updated_at", None)
    return it


def _extract(app, org, desk, tid, vid, checklist):
    w = worker_client(app, org["worker_token"])
    assert desk.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "extract_requirements", "document_version_ids": [vid]}).status_code == 202
    job = w.post("/api/v1/worker/jobs/lease", json={"worker_id": "x", "capabilities": ["extract_requirements"]}).json()
    assert job["job_type"] == "extract_requirements"
    r = w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job, {"checklist": checklist}))
    assert r.status_code == 202, r.text


def test_checklist_from_a_result_with_status_owner_audit_and_carry_over(app, owner, contracts):
    org = make_org(owner, {"desk": ["bid_desk"], "viewer": ["viewer"]})
    desk, viewer = login(app, org["users"]["desk"]), login(app, org["users"]["viewer"])
    tid = new_tender(desk)["tender_id"]
    vid = upload(desk, tid, pdf_bytes(f"{tid}-rfp")).json()["document_version_id"]
    assert _runner(app, org).run_once() == "succeeded"                                   # the parse
    assert desk.get(f"/api/v1/tenders/{tid}/checklist").json() == []

    first = [_item(tid, vid, "Integrity pact", serial="16", form_ref="Annexure 20"),
             _item(tid, vid, "Audited financial statements", group="eligibility_proof", for_requirement="Turnover of Rs. 12 crore"),
             _item(tid, vid, "Covering letter", serial="1")]
    assert all(contracts.errors("checklist-item", i) == [] for i in first)
    _extract(app, org, desk, tid, vid, first)
    got = desk.get(f"/api/v1/tenders/{tid}/checklist").json()
    assert [i["name"] for i in got] == ["Integrity pact", "Covering letter", "Audited financial statements"]   # groups in order
    assert all(contracts.errors("checklist-item", i) == [] and i["status"] == "pending" for i in got)
    pact = got[0]

    url = f"/api/v1/checklist-items/{pact['checklist_item_id']}"
    assert viewer.post(url, json={"status": "done"}).status_code == 403
    assert desk.post(url, json={"status": "submitted"}).status_code == 422
    r = desk.post(url, json={"status": "in_progress", "owner": "  Priya (bid desk) ", "row_version": pact["row_version"]})
    assert r.status_code == 200 and r.json()["status"] == "in_progress" and r.json()["owner"] == "Priya (bid desk)"
    assert desk.post(url, json={"status": "done", "row_version": pact["row_version"]}).status_code == 409   # stale
    assert desk.post(url, json={"note": "Signed copy with legal"}).json()["owner"] == "Priya (bid desk)"     # owner kept
    with owner.begin() as c:
        from sqlalchemy import text
        ev = c.execute(text("SELECT before, after FROM audit_event WHERE action = 'checklist.update' AND entity_id = :i ORDER BY id"),
                       {"i": pact["checklist_item_id"]}).all()
    assert len(ev) == 2 and ev[0][0]["status"] == "pending" and ev[0][1]["status"] == "in_progress"

    # A newer run on the same document: same names keep their status and owner, a dropped one goes, a new one starts pending.
    second = [_item(tid, vid, "Integrity pact", serial="16", form_ref="Annexure 20"),
              _item(tid, vid, "Letter of authorization", serial="12")]
    _extract(app, org, desk, tid, vid, second)
    now = {i["name"]: i for i in desk.get(f"/api/v1/tenders/{tid}/checklist").json()}
    assert set(now) == {"Integrity pact", "Letter of authorization"}
    assert now["Integrity pact"]["status"] == "in_progress" and now["Integrity pact"]["owner"] == "Priya (bid desk)"
    assert now["Integrity pact"]["note"] == "Signed copy with legal" and now["Letter of authorization"]["status"] == "pending"
    assert desk.post(url, json={"status": "done"}).status_code == 409                       # the old row was replaced


def test_checklist_is_isolated_and_must_cite_the_jobs_document(app, owner, org_b):
    org = make_org(owner, {"desk": ["bid_desk"]})
    desk = login(app, org["users"]["desk"])
    tid = new_tender(desk)["tender_id"]
    vids = [upload(desk, tid, pdf_bytes(f"{tid}-{n}")).json()["document_version_id"] for n in range(2)]
    run = _runner(app, org)
    assert run.run_once() == "succeeded" and run.run_once() == "succeeded"
    w = worker_client(app, org["worker_token"])
    desk.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "extract_requirements", "document_version_ids": [vids[0]]})
    job = w.post("/api/v1/worker/jobs/lease", json={"worker_id": "x", "capabilities": ["extract_requirements"]}).json()
    bad = {"checklist": [_item(tid, vids[1], "Integrity pact")]}                       # cites a document the job did not read
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job, bad)).status_code == 422
    other = login(app, org_b["users"]["desk"])
    assert other.get(f"/api/v1/tenders/{tid}/checklist").status_code == 404
