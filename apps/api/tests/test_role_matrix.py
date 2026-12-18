"""FR-19 acceptance (P6b, decision D-013): every role in the matrix passes allow and deny tests on the API.

For each permission, one endpoint that needs exactly that permission is called by one user of each role. A role the
matrix allows must not get 403 (it may get 404, 409 or 422 for the deliberately empty request); every other role must
get 403. The matrix itself is security.PERMISSIONS (Document 07 section 2, extended by D-011 to D-014)."""
import uuid

import pytest
from sqlalchemy import text

from conftest import login, make_org, pdf_bytes
from tip_api.security import PERMISSIONS

ROLES = ["bid_desk", "sales", "presales", "finance", "commercial", "manager", "admin", "ai_steward", "viewer"]
R = lambda: str(uuid.uuid4())  # noqa: E731


def calls(tid: str, rv: int):
    return {
        "tender.view": lambda c: c.get("/api/v1/tenders"),
        "tender.create": lambda c: c.post("/api/v1/tenders", json={"title": "Matrix"}),
        "document.upload": lambda c: c.post(f"/api/v1/tenders/{tid}/documents", files={"file": ("a.pdf", pdf_bytes(R()), "application/pdf")}),
        "analysis.start": lambda c: c.post(f"/api/v1/tenders/{tid}/jobs", json={"job_type": "reconcile_requirements"}),
        "requirement.review": lambda c: c.post("/api/v1/reviews", json={"target_id": R(), "action": "approve"}, headers={"If-Match": "1"}),
        "conflict.resolve": lambda c: c.post(f"/api/v1/conflicts/{R()}/resolve", json={"resolution": "x"}),
        "checklist.update": lambda c: c.post(f"/api/v1/checklist-items/{R()}", json={}),
        "compliance.review": lambda c: c.post("/api/v1/compliance-results/oem", json={"result_ids": [R()], "action": "request"}),
        "task.assign": lambda c: c.post("/api/v1/tasks", json={}),
        "decision.record": lambda c: c.post(f"/api/v1/tenders/{tid}/decision", json={"decision": "no_go", "rationale": "x"}),
        "bid.approve": lambda c: c.post(f"/api/v1/tenders/{tid}-final/transitions", json={}),     # replaced below
        "price.view": lambda c: c.post(f"/api/v1/tenders/{tid}/score-scenarios", json={}),
        "export.create": lambda c: c.post(f"/api/v1/tenders/{tid}/exports/json_bundle"),
        "user.manage": lambda c: c.post("/api/v1/users", json={}),
        "pack.activate": lambda c: c.post(f"/api/v1/packs/{R()}/activate", json={}),
        "audit.view": lambda c: c.get("/api/v1/audit/verify"),
        "ai.configure": lambda c: c.get("/api/v1/ai-settings"),                 # D-016
        "tender.advance": None,                                       # its own draft tender, below
        "company.manage": lambda c: c.post("/api/v1/company/evidence", json={}),
        "triage.manage": lambda c: c.post(f"/api/v1/feedback/{R()}/triage", json={}),
        "tender.delete": lambda c: c.request("DELETE", f"/api/v1/tenders/{R()}", json={"confirm_title": "x"}),   # D-018
    }


@pytest.fixture(scope="module")
def matrix_org(app, owner):
    org = make_org(owner, {r: [r] for r in ROLES})
    clients = {r: login(app, org["users"][r]) for r in ROLES}
    tid = clients["bid_desk"].post("/api/v1/tenders", json={"title": "Role matrix"}).json()["tender_id"]
    final = clients["bid_desk"].post("/api/v1/tenders", json={"title": "Role matrix, final review"}).json()["tender_id"]
    draft = clients["bid_desk"].post("/api/v1/tenders", json={"title": "Role matrix, draft"}).json()["tender_id"]
    with owner.begin() as c:
        c.execute(text("UPDATE tender SET state = 'final_review' WHERE id = :t"), {"t": final})
        rv = c.execute(text("SELECT row_version FROM tender WHERE id = :t"), {"t": tid}).scalar()
        frv = c.execute(text("SELECT row_version FROM tender WHERE id = :t"), {"t": final}).scalar()
        drv = c.execute(text("SELECT row_version FROM tender WHERE id = :t"), {"t": draft}).scalar()
    return clients, tid, rv, final, frv, draft, drv


@pytest.mark.parametrize("perm", sorted(PERMISSIONS))
def test_every_role_is_allowed_or_refused_as_the_matrix_says(matrix_org, perm):
    clients, tid, rv, final, frv, draft, drv = matrix_org
    fn = calls(tid, rv).get(perm)
    if perm == "tender.advance":     # cancelling a draft needs tender.advance (and a reason, so 422 when allowed)
        def fn(c):
            return c.post(f"/api/v1/tenders/{draft}/transitions", json={"to_state": "cancelled"}, headers={"If-Match": str(drv)})
    if perm == "bid.approve":        # returning a bid from final review needs bid.approve (and a reason, so 422 when allowed)
        def fn(c):
            return c.post(f"/api/v1/tenders/{final}/transitions", json={"to_state": "in_preparation"}, headers={"If-Match": str(frv)})
    assert fn, f"no endpoint mapped for {perm}"
    for role in ROLES:
        status = fn(clients[role]).status_code
        if role in PERMISSIONS[perm]:
            assert status != 403, f"{role} should be allowed {perm} (got {status})"
        else:
            assert status == 403, f"{role} should be refused {perm} (got {status})"
