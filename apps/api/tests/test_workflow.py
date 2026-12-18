"""P6a (contract 1.10.0, decision D-011): tender lifecycle with guards, company evidence, eligibility, the go/no-go brief
and the Manager's recorded decision (FR-18, FR-25, FR-26, FR-27, FR-28)."""
import uuid

import pytest
from sqlalchemy import text

from conftest import login, make_org, pdf_bytes
from helpers import cdr, requirement, submit
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender

TURNOVER = "The bidder must have average annual turnover of Rs. 12 Crore (MSE / Start-ups - Rs. 7.50 Crores) in the last three financial years"


def move(c, tid, to, **kw):
    v = c.get(f"/api/v1/tenders/{tid}").json()
    rv = c.get(f"/api/v1/tenders/{tid}/transitions").json()["row_version"]
    return c.post(f"/api/v1/tenders/{tid}/transitions", json={"to_state": to, **kw}, headers={"If-Match": str(rv)}), v


@pytest.fixture
def setup(app, owner):
    org = make_org(owner, {"desk": ["bid_desk"], "viewer": ["viewer"], "manager": ["manager"], "finance": ["finance"]})
    desk, viewer, mgr, fin = (login(app, org["users"][k]) for k in ("desk", "viewer", "manager", "finance"))
    tid = new_tender(desk)["tender_id"]
    vid = upload(desk, tid, pdf_bytes(f"{tid}-rfp"), doc_type="rfp").json()["document_version_id"]
    turnover = requirement(tid, vid, TURNOVER, page=77, category="eligibility", modality="mandatory", disqualifying=True)
    other = requirement(tid, vid, "The bidder shall deploy the solution on premises", page=30, category="technical", modality="mandatory",
                        disqualifying=False)
    submit(app, org, {"canonical_document": cdr(vid), "requirements": [turnover, other]}, "parse_document")
    return {"org": org, "desk": desk, "viewer": viewer, "mgr": mgr, "fin": fin, "tid": tid, "vid": vid, "turnover": turnover}


def test_company_evidence_records(setup, owner):
    s = setup
    url = "/api/v1/company/evidence"
    assert s["viewer"].post(url, json={"kind": "turnover", "title": "FY 2024-25", "fact": {"amount": 1, "period": "FY 2024-25"}}).status_code == 403
    assert s["fin"].post(url, json={"kind": "turnover", "title": "FY 2024-25", "fact": {"period": "FY 2024-25"}}).status_code == 422
    assert s["fin"].post(url, json={"kind": "turnover", "title": "x", "fact": {"amount": -5, "period": "FY"}}).status_code == 422
    r = s["fin"].post(url, json={"kind": "certification", "title": "ISO/IEC 27001:2022", "valid_to": "2025-01-01"})
    assert r.status_code == 201 and r.json()["expired"] is True
    e = r.json()
    u = s["fin"].post(f"{url}/{e['evidence_id']}", json={"valid_to": "2028-01-01", "row_version": e["row_version"]})
    assert u.status_code == 200 and u.json()["expired"] is False and u.json()["row_version"] == 2
    assert s["fin"].post(f"{url}/{e['evidence_id']}", json={"is_active": False, "row_version": 1}).status_code == 409
    assert s["fin"].post(f"{url}/{e['evidence_id']}", json={"is_active": False, "row_version": 2}).json()["is_active"] is False
    assert s["viewer"].get(url).json() == [] and len(s["viewer"].get(url + "?include_inactive=true").json()) == 1
    with owner.begin() as c:
        n = c.execute(text("SELECT count(*) FROM audit_event WHERE entity_id = :i AND action LIKE 'company_evidence.%'"), {"i": e["evidence_id"]}).scalar()
    assert n == 3


def test_lifecycle_brief_and_decision(setup, owner):
    s = setup
    desk, mgr, viewer, tid = s["desk"], s["mgr"], s["viewer"], s["tid"]
    assert desk.get(f"/api/v1/tenders/{tid}").json()["state"] == "analysis_ready"
    tr = desk.get(f"/api/v1/tenders/{tid}/transitions").json()
    ask = next(a for a in tr["allowed"] if a["to_state"] == "go_no_go_pending")
    assert ask["permitted"] and ask["blocked_by"] == []
    assert not next(a for a in viewer.get(f"/api/v1/tenders/{tid}/transitions").json()["allowed"] if a["to_state"] == "go_no_go_pending")["permitted"]
    assert desk.post(f"/api/v1/tenders/{tid}/transitions", json={"to_state": "go_no_go_pending"}).status_code == 428
    assert desk.post(f"/api/v1/tenders/{tid}/transitions", json={"to_state": "go_no_go_pending"}, headers={"If-Match": "999"}).status_code == 409
    assert move(viewer, tid, "go_no_go_pending")[0].status_code == 403
    assert move(desk, tid, "submitted")[0].status_code == 409                                    # not a move from here
    assert move(desk, tid, "go_no_go_pending")[0].json()["state"] == "go_no_go_pending"
    assert move(desk, tid, "in_preparation")[0].status_code == 409                               # only through the decision

    # The brief: turnover not met (no records) is a gap; a critical conflict blocks "go" outright
    b = mgr.get(f"/api/v1/tenders/{tid}/brief").json()
    assert b["eligibility"]["counts"]["data_not_found"] == 1 and b["gaps"][0]["kind"] == "eligibility" and b["blockers"] == []
    cid = str(uuid.uuid4())
    with owner.begin() as c:
        c.execute(text("""INSERT INTO conflict (id, organization_id, tender_id, attribute, severity, status, payload)
                          VALUES (:i, :o, :t, 'gem.mse_relaxation', 'critical', 'open', '{}')"""), {"i": cid, "o": s["org"]["org_id"], "t": tid})
    d = {"decision": "go", "rationale": "Strong fit with our DPDP product"}
    assert desk.post(f"/api/v1/tenders/{tid}/decision", json=d).status_code == 403
    r = mgr.post(f"/api/v1/tenders/{tid}/decision", json={**d, "override_reason": "Board approved the risk"})
    assert r.status_code == 409 and "critical conflict" in r.json()["title"]
    with owner.begin() as c:
        c.execute(text("UPDATE conflict SET status = 'resolved' WHERE id = :i"), {"i": cid})
    r = mgr.post(f"/api/v1/tenders/{tid}/decision", json=d)
    assert r.status_code == 409 and "override" in r.json()["title"]                              # mandatory turnover unknown

    # Company records turn the gap into "met" through the MSE relaxation; the decision then needs no override
    for fy, amt in (("FY 2022-23", 70_000_000), ("FY 2023-24", 80_000_000), ("FY 2024-25", 90_000_000)):
        assert s["fin"].post("/api/v1/company/evidence", json={"kind": "turnover", "title": fy, "fact": {"amount": amt, "period": fy}}).status_code == 201
    el = mgr.get(f"/api/v1/tenders/{tid}/eligibility").json()
    assert el["items"][0]["status"] == "not_met" and el["counts"]["not_met"] == 1                  # Rs. 8 crore < Rs. 12 crore
    s["fin"].post("/api/v1/company/evidence", json={"kind": "registration", "title": "Udyam registration (MSE)"})
    el = mgr.get(f"/api/v1/tenders/{tid}/eligibility").json()
    assert el["items"][0]["status"] == "met" and "relaxation" in el["items"][0]["threshold"]
    r = mgr.post(f"/api/v1/tenders/{tid}/decision", json=d)
    assert r.status_code == 201 and r.json()["tender"]["state"] == "in_preparation"
    b = mgr.get(f"/api/v1/tenders/{tid}/brief").json()
    assert b["decisions"][0]["decision"] == "go" and b["decisions"][0]["override_reason"] is None
    with owner.begin() as c:
        snap = c.execute(text("SELECT snapshot FROM decision WHERE tender_id = :t"), {"t": tid}).scalar()
        assert snap["eligibility"]["counts"]["met"] == 1
    with pytest.raises(Exception, match="E_IMMUTABLE"):
        with owner.begin() as c:
            c.execute(text("UPDATE decision SET decision = 'no_go' WHERE tender_id = :t"), {"t": tid})

    # Preparation to submission: the checklist and the "may reject" items gate the moves
    with owner.begin() as c:
        c.execute(text("""INSERT INTO checklist_item (id, organization_id, tender_id, document_version_id, grp, name, payload, run_id)
                          VALUES (:i, :o, :t, :v, 'bid_documents', 'Integrity pact', '{}', :r)"""),
                  {"i": str(uuid.uuid4()), "o": s["org"]["org_id"], "t": tid, "v": s["vid"], "r": str(uuid.uuid4())})
    r = move(desk, tid, "final_review")[0]
    assert r.status_code == 409 and "checklist" in r.json()["title"]
    item = desk.get(f"/api/v1/tenders/{tid}/checklist").json()[0]
    desk.post(f"/api/v1/checklist-items/{item['checklist_item_id']}", json={"status": "done"})
    assert move(desk, tid, "final_review")[0].json()["state"] == "final_review"
    assert move(desk, tid, "ready_to_submit")[0].status_code == 403                               # the Manager approves
    assert move(mgr, tid, "in_preparation")[0].status_code == 422                                 # returning needs a reason
    r = move(mgr, tid, "ready_to_submit")[0]
    assert r.status_code == 409 and "may reject" in r.json()["title"]
    rv = desk.get(f"/api/v1/tenders/{tid}/reviews").json()
    q = next(x for x in rv if x["requirement_id"] == s["turnover"]["requirement_id"])
    assert mgr.post("/api/v1/reviews", json={"target_id": q["requirement_id"], "action": "approve"},
                    headers={"If-Match": str(q["row_version"])}).status_code == 201
    assert move(mgr, tid, "ready_to_submit")[0].json()["state"] == "ready_to_submit"
    assert move(desk, tid, "submitted")[0].status_code == 422                                      # portal reference
    assert move(desk, tid, "submitted", portal_reference="GEM/2026/B/1234567")[0].json()["state"] == "submitted"
    assert move(desk, tid, "won")[0].json()["state"] == "won"
    h = desk.get(f"/api/v1/tenders/{tid}/transitions").json()
    assert [x["to_state"] for x in h["history"]] == ["go_no_go_pending", "in_preparation", "final_review", "ready_to_submit", "submitted", "won"]
    assert h["history"][4]["portal_reference"] == "GEM/2026/B/1234567" and h["read_only"] is True and h["allowed"] == []


def test_no_go_keeps_preparation_closed(setup):
    mgr, tid = setup["mgr"], setup["tid"]
    assert move(mgr, tid, "go_no_go_pending")[0].status_code == 200
    response = mgr.post(f"/api/v1/tenders/{tid}/decision", json={"decision": "no_go", "rationale": "Evidence is incomplete"})
    assert response.status_code == 201 and response.json()["tender"]["state"] == "no_go"
    assert move(mgr, tid, "final_review")[0].status_code == 409
    moves = mgr.get(f"/api/v1/tenders/{tid}/transitions").json()
    assert moves["read_only"] and {m["to_state"] for m in moves["allowed"]} == {"go_no_go_pending"}
