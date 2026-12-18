"""P6b (contract 1.12.0, decision D-013): user administration (FR-19), tasks (FR-20), retention and read-only closed
tenders (FR-21), and refused actions audited."""
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import PASSWORD, login, make_org, pdf_bytes
from helpers import cdr, requirement, submit
from test_documents_and_audit import upload
from test_identity_and_isolation import new_tender


def test_user_administration(app, owner):
    org = make_org(owner, {"admin": ["admin"], "desk": ["bid_desk"], "viewer": ["viewer"]})
    admin, desk, viewer = (login(app, org["users"][k]) for k in ("admin", "desk", "viewer"))
    new = {"email": f"priya-{org['org_id'][:6]}@example.test", "display_name": "Priya", "roles": ["presales"], "password": "short"}
    assert desk.post("/api/v1/users", json={**new, "password": PASSWORD + "x"}).status_code == 403
    assert admin.post("/api/v1/users", json=new).status_code == 422                                  # password too short
    assert admin.post("/api/v1/users", json={**new, "roles": ["wizard"], "password": "a-long-enough-password"}).status_code == 422
    u = admin.post("/api/v1/users", json={**new, "password": "a-long-enough-password"})
    assert u.status_code == 201 and u.json()["roles"] == ["presales"]
    uid = u.json()["user_id"]
    assert admin.post("/api/v1/users", json={**new, "password": "a-long-enough-password"}).status_code == 409
    assert all("email" not in x for x in viewer.get("/api/v1/users").json())                       # colleagues see names only
    me = admin.get("/api/v1/users/me").json()["user_id"]
    assert admin.post(f"/api/v1/users/{me}", json={"roles": ["viewer"]}).status_code == 409          # cannot remove own admin
    priya = TestClient(app)
    assert priya.post("/api/v1/auth/login", json={"email": new["email"], "password": "a-long-enough-password"}).status_code == 204
    assert priya.get("/api/v1/users/me").json()["roles"] == ["presales"]
    r = admin.post(f"/api/v1/users/{uid}", json={"roles": ["presales", "manager"]})
    assert r.json()["roles"] == ["manager", "presales"]
    assert priya.get("/api/v1/users/me").status_code == 401                                          # roles changed: sign in again
    assert priya.post("/api/v1/auth/login", json={"email": new["email"], "password": "a-long-enough-password"}).status_code == 204
    assert admin.post(f"/api/v1/users/{uid}/password", json={"password": "another-long-password"}).status_code == 204
    assert priya.get("/api/v1/users/me").status_code == 401
    assert admin.post(f"/api/v1/users/{uid}", json={"is_active": False}).json()["is_active"] is False
    assert priya.post("/api/v1/auth/login", json={"email": new["email"], "password": "another-long-password"}).status_code == 401
    with owner.begin() as c:
        acts = [a for (a,) in c.execute(text("SELECT action FROM audit_event WHERE entity_id = :u ORDER BY id"), {"u": uid})]
        denied = c.execute(text("""SELECT after FROM audit_event WHERE action = 'access.denied' AND organization_id = :o"""), {"o": org["org_id"]}).all()
    assert acts.count("user.update") == 2 and "user.create" in acts and "user.password_reset" in acts
    assert denied and denied[0][0]["route"] == "/users"                                       # the bid desk's attempt


def test_tasks_bulk_assign_and_state_machine(app, owner):
    org = make_org(owner, {"desk": ["bid_desk"], "pre": ["presales"], "fin": ["finance"], "gone": ["viewer"]})
    desk, pre, fin = (login(app, org["users"][k]) for k in ("desk", "pre", "fin"))
    tid = new_tender(desk)["tender_id"]
    vid = upload(desk, tid, pdf_bytes(f"{tid}-rfp")).json()["document_version_id"]
    reqs = [requirement(tid, vid, f"The bidder shall submit document {i}") for i in range(5)]
    submit(app, org, {"canonical_document": cdr(vid), "requirements": reqs}, "parse_document")
    users = {u["display_name"]: u["user_id"] for u in desk.get("/api/v1/users").json()}
    due = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    body = {"tender_id": tid, "assignee_id": users["Pre"], "due_at": due, "items": [{"type": "requirement", "id": r["requirement_id"]} for r in reqs]}
    assert pre.post("/api/v1/tasks", json=body).status_code == 403                                   # pre-sales does not assign
    made = desk.post("/api/v1/tasks", json=body)
    assert made.status_code == 201 and len(made.json()) == 5 and made.json()[0]["title"].startswith("The bidder shall submit")
    mine = pre.get("/api/v1/tasks?assignee=me").json()
    assert len(mine) == 5 and all(t["overdue"] for t in mine) and len(pre.get("/api/v1/tasks?overdue=true").json()) == 5
    with owner.begin() as c:
        c.execute(text("UPDATE app_user SET is_active = false WHERE email = :e"), {"e": org["users"]["gone"]})
    assert desk.post("/api/v1/tasks", json={**body, "assignee_id": users["Gone"]}).status_code == 422  # inactive assignee rejected
    other = new_tender(desk, "Other")["tender_id"]
    assert desk.post("/api/v1/tasks", json={**body, "tender_id": other}).status_code == 422          # items of another tender

    k = mine[0]["task_id"]
    mv = lambda c, to, **kw: c.post(f"/api/v1/tasks/{k}/transitions", json={"to_state": to, **kw})  # noqa: E731
    assert mv(fin, "in_progress").status_code == 403                                                  # not the assignee
    assert mv(pre, "approved").status_code == 409                                                     # not a move from open
    assert mv(pre, "in_progress").json()["state"] == "in_progress"
    assert mv(pre, "submitted").json()["state"] == "submitted"
    assert mv(pre, "approved").status_code == 403                                                     # the assignee cannot approve
    assert mv(desk, "rejected").status_code == 422                                                    # a reason is required
    assert mv(desk, "rejected", comment="Attach the signed copy").json()["state"] == "rejected"
    assert mv(pre, "in_progress").status_code == 200 and mv(pre, "submitted").status_code == 200
    assert mv(desk, "approved").json()["state"] == "approved" and mv(desk, "approved").status_code == 409
    second = mine[1]["task_id"]
    assert desk.post(f"/api/v1/tasks/{second}/assign", json={"assignee_id": users["Fin"]}).json()["assignee_name"] == "Fin"
    h = desk.get(f"/api/v1/tasks/{second}/history").json()
    assert h[-1]["comment"] == "Reassigned from Pre to Fin"
    assert [e["to_state"] for e in desk.get(f"/api/v1/tasks/{k}/history").json()] == ["open", "in_progress", "submitted", "rejected", "in_progress", "submitted", "approved"]
    dash = {r["tender"]["tender_id"]: r for r in desk.get("/api/v1/dashboard").json()["items"]}
    assert dash[tid]["tasks_open"] == 4 and dash[tid]["tasks_overdue"] == 4


def test_closed_tenders_are_read_only_and_retention_needs_an_administrator(app, owner):
    org = make_org(owner, {"desk": ["bid_desk"], "mgr": ["manager"], "admin": ["admin"]})
    desk, mgr, admin = (login(app, org["users"][k]) for k in ("desk", "mgr", "admin"))
    t = new_tender(desk, "Old DPDP bid")
    tid = t["tender_id"]
    vid = upload(desk, tid, pdf_bytes(f"{tid}-old")).json()["document_version_id"]
    submit(app, org, {"canonical_document": cdr(vid)}, "parse_document")
    assert mgr.post(f"/api/v1/tenders/{tid}/retention-requests", json={"reason": "Closed"}).status_code == 409     # not closed yet
    with owner.begin() as c:
        c.execute(text("UPDATE tender SET state = 'lost' WHERE id = :t"), {"t": tid})
    r = upload(desk, tid, pdf_bytes(f"{tid}-new"))
    assert r.status_code == 409 and "closed" in r.json()["title"]
    assert [x["tender_id"] for x in desk.get("/api/v1/tenders?q=old dpdp").json()["items"]] == [tid]                 # still searchable
    assert desk.post(f"/api/v1/tenders/{tid}/retention-requests", json={"reason": "x"}).status_code == 403
    req = mgr.post(f"/api/v1/tenders/{tid}/retention-requests", json={"reason": "Lost in 2024; keep the outcome only"}).json()
    assert mgr.post(f"/api/v1/tenders/{tid}/retention-requests", json={"reason": "again"}).status_code == 409
    assert mgr.post(f"/api/v1/retention-requests/{req['request_id']}/decide", json={"approve": True}).status_code == 403
    assert desk.get(f"/api/v1/document-versions/{vid}/content").status_code == 200
    d = admin.post(f"/api/v1/retention-requests/{req['request_id']}/decide", json={"approve": True, "note": "Policy: 2 years"})
    assert d.status_code == 200 and d.json()["state"] == "approved" and d.json()["files_deleted"] == 1
    assert desk.get(f"/api/v1/document-versions/{vid}/content").status_code == 410
    assert desk.get(f"/api/v1/document-versions/{vid}/coverage").status_code == 404                  # the parse is gone too
    assert desk.get(f"/api/v1/tenders/{tid}").json()["state"] == "lost"                              # the record and outcome stay
    assert admin.post(f"/api/v1/retention-requests/{req['request_id']}/decide", json={"approve": False}).status_code == 409
