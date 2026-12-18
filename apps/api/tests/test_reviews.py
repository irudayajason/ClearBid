"""Review service (P3-03): approve, correct, reject; original kept; audit and feedback; If-Match; carry-over (KI-17)."""
import pytest
from sqlalchemy import create_engine, text

from conftest import login, worker_client
from test_worker_api import _result, lease, setup_job


def analysed(app, org):
    """A tender with one extracted item (the contract example) and its review state."""
    c, t, v = setup_job(app, org)
    w = worker_client(app, org["worker_token"])
    job = lease(w).json()
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=_result(job)).status_code == 202
    return c, t, v, w


def item(c, t):
    reqs = c.get(f"/api/v1/tenders/{t['tender_id']}/requirements").json()
    state = {s["requirement_id"]: s for s in c.get(f"/api/v1/tenders/{t['tender_id']}/reviews").json()}
    assert len(reqs) == 1
    return reqs[0], state[reqs[0]["requirement_id"]]


def review(c, rid, version, **body):
    headers = {} if version is None else {"If-Match": str(version)}
    return c.post("/api/v1/reviews", json={"target_id": rid, **body}, headers=headers)


def test_correction_keeps_original_and_is_audited(app, org_a, contracts, dbs):
    c, t, _, _ = analysed(app, org_a)
    req, st = item(c, t)
    assert st["review_status"] == "pending" and st["needs_review"] is True
    r = review(c, req["requirement_id"], st["row_version"], action="correct", reason_code="wrong_value",
               after={"value": 120000000, "unit": "INR", "note": "Rs 12 Crore is the general limit"}, comment="MSE value was taken")
    assert r.status_code == 201, r.text
    fb = r.json()
    assert contracts.errors("feedback-correction", fb) == []
    assert fb["reviewer_id"] and fb["organization_id"] == org_a["org_id"] and fb["run_id"] == req["run_id"]
    assert fb["before"]["normalized"]["value"] == 75000000 and fb["after"]["value"] == 120000000
    assert r.headers["etag"] == str(st["row_version"] + 1)
    req2, st2 = item(c, t)                                            # reload
    assert req2["normalized"] == req["normalized"] and req2["sources"] == req["sources"] and req2["text"] == req["text"]
    assert st2["review_status"] == "corrected" and st2["reviewed_value"]["value"] == 120000000
    assert st2["reviewed_by_name"] == "Desk" and st2["needs_review"] is False
    hist = c.get(f"/api/v1/requirements/{req['requirement_id']}/history").json()
    assert [h["action"] for h in hist] == ["correct"] and hist[0]["reviewer_name"] == "Desk"
    with create_engine(dbs["owner"]).begin() as conn:
        ev = conn.execute(text("SELECT action, actor_id, after FROM audit_event WHERE entity_id = :i ORDER BY id"),
                          {"i": req["requirement_id"]}).all()
    assert ev[-1][0] == "review.correct" and ev[-1][2]["feedback_id"] == fb["feedback_id"]
    assert "120000000" not in str(ev[-1][2])                         # values live in feedback, not in the audit log
    assert login(app, org_a["users"]["manager"]).get("/api/v1/audit/verify").json()["ok"] is True


def test_approve_then_reapprove_and_versions(app, org_a):
    c, t, _, _ = analysed(app, org_a)
    req, st = item(c, t)
    rid, v = req["requirement_id"], st["row_version"]
    assert review(c, rid, None, action="approve").json()["code"] == "E_PRECONDITION_REQUIRED"
    assert review(c, rid, None, action="approve").status_code == 428
    assert review(c, rid, "abc", action="approve").status_code == 422
    assert review(c, rid, v, action="approve").status_code == 201
    stale = review(c, rid, v, action="reject", reason_code="false_item")      # someone else already reviewed
    assert stale.status_code == 409 and stale.json()["code"] == "E_STALE_VERSION"
    assert review(c, rid, v + 1, action="reject", reason_code="false_item").status_code == 201
    _, st2 = item(c, t)
    assert st2["review_status"] == "rejected" and st2["row_version"] == v + 2
    assert [h["action"] for h in c.get(f"/api/v1/requirements/{rid}/history").json()] == ["approve", "reject"]


@pytest.mark.parametrize("body", [
    {"action": "correct", "reason_code": "wrong_value"},                             # no value
    {"action": "correct", "after": {"value": 1}},                                     # no reason
    {"action": "reject"},                                                             # no reason
    {"action": "approve", "after": {"value": 1}},                                     # approve takes no value
    {"action": "add_missing", "reason_code": "missed_item"},                          # P4
    {"action": "approve", "target_type": "conflict"},                                 # P4
])
def test_invalid_reviews_rejected(app, org_a, body):
    c, t, _, _ = analysed(app, org_a)
    req, st = item(c, t)
    r = review(c, req["requirement_id"], st["row_version"], **body)
    assert r.status_code == 422 and r.json()["code"] == "E_VALIDATION"


def test_client_cannot_claim_another_reviewer(app, org_a):
    c, t, _, _ = analysed(app, org_a)
    req, st = item(c, t)
    r = review(c, req["requirement_id"], st["row_version"], action="approve", reviewer_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    assert r.status_code == 422                                                       # unknown field refused


def test_permissions_and_isolation(app, org_a, org_b):
    c, t, _, _ = analysed(app, org_a)
    req, st = item(c, t)
    viewer = login(app, org_a["users"]["viewer"])
    assert review(viewer, req["requirement_id"], st["row_version"], action="approve").json()["code"] == "E_FORBIDDEN"
    other = login(app, org_b["users"]["desk"])
    assert review(other, req["requirement_id"], st["row_version"], action="approve").status_code == 404
    assert other.get(f"/api/v1/requirements/{req['requirement_id']}/history").status_code == 404
    assert other.get(f"/api/v1/tenders/{t['tender_id']}/reviews").status_code == 404


def test_feedback_is_append_only(app, org_a, dbs):
    c, t, _, _ = analysed(app, org_a)
    req, st = item(c, t)
    fb = review(c, req["requirement_id"], st["row_version"], action="approve").json()
    for sql in ["UPDATE feedback SET comment = 'x' WHERE id = :i", "DELETE FROM feedback WHERE id = :i"]:
        with pytest.raises(Exception):
            with create_engine(dbs["app"]).begin() as conn:
                conn.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": org_a["org_id"]})
                conn.execute(text(sql), {"i": fb["feedback_id"]})


def reparse(c, t, v, w, quote=None):
    c.post(f"/api/v1/tenders/{t['tender_id']}/jobs", headers={"Idempotency-Key": f"re-{quote}-{v['document_version_id']}"},
           json={"job_type": "parse_document", "document_version_ids": [v["document_version_id"]]})
    job = lease(w).json()
    body = _result(job)
    if quote:
        body["requirements"][0]["sources"][0]["quote"] = quote
    assert w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body).status_code == 202


def test_decision_carries_over_when_attribute_and_quote_match(app, org_a):
    c, t, v, w = analysed(app, org_a)
    req, st = item(c, t)
    assert review(c, req["requirement_id"], st["row_version"], action="correct", reason_code="wrong_value",
                  after={"value": 120000000}).status_code == 201
    reparse(c, t, v, w)
    new, nst = item(c, t)
    assert new["requirement_id"] != req["requirement_id"]
    assert nst["review_status"] == "corrected" and nst["reviewed_value"] == {"value": 120000000} and nst["reviewed_by_name"] == "Desk"


def test_decision_does_not_carry_over_when_quote_changed(app, org_a):
    c, t, v, w = analysed(app, org_a)
    req, st = item(c, t)
    assert review(c, req["requirement_id"], st["row_version"], action="approve").status_code == 201
    reparse(c, t, v, w, quote="average annual turnover of Rs. 15 Crore")
    _, nst = item(c, t)
    assert nst["review_status"] == "pending" and nst["needs_review"] is True and nst["reviewed_value"] is None


def test_superseded_item_cannot_be_reviewed(app, org_a):
    c, t, v, w = analysed(app, org_a)
    req, st = item(c, t)
    reparse(c, t, v, w)
    r = review(c, req["requirement_id"], st["row_version"], action="approve")
    assert r.status_code == 409 and r.json()["code"] == "E_CONFLICT_STATE"
