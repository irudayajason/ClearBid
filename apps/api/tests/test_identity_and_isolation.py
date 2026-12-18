from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from conftest import login, pdf_bytes, worker_client


def new_tender(c, title="Bank of Baroda DPDP"):
    r = c.post("/api/v1/tenders", json={"title": title, "portal": "gem"})
    assert r.status_code == 201, r.text
    return r.json()


def test_login_failure_has_stable_code(app, org_a, contracts):
    r = TestClient(app).post("/api/v1/auth/login", json={"email": org_a["users"]["desk"], "password": "wrong"})
    assert r.status_code == 401 and r.json()["code"] == "E_UNAUTHENTICATED"
    assert r.headers["content-type"].startswith("application/problem+json")
    assert contracts.errors("error", r.json()) == []
    r = TestClient(app).post("/api/v1/auth/login", json={"email": "nobody@example.test", "password": "x"})
    assert r.status_code == 401


def test_unauthenticated_and_logout(app, org_a):
    assert TestClient(app).get("/api/v1/tenders").json()["code"] == "E_UNAUTHENTICATED"
    c = login(app, org_a["users"]["desk"])
    assert c.get("/api/v1/users/me").status_code == 200
    c.post("/api/v1/auth/logout")
    assert c.get("/api/v1/users/me").status_code == 401


def test_me_lists_server_side_permissions(app, org_a):
    me = login(app, org_a["users"]["desk"]).get("/api/v1/users/me").json()
    assert me["roles"] == ["bid_desk"] and "tender.create" in me["permissions"] and "decision.record" not in me["permissions"]


def test_viewer_cannot_create_or_upload(app, org_a):
    desk, viewer = login(app, org_a["users"]["desk"]), login(app, org_a["users"]["viewer"])
    r = viewer.post("/api/v1/tenders", json={"title": "x"})
    assert r.status_code == 403 and r.json()["code"] == "E_FORBIDDEN"
    t = new_tender(desk)
    assert viewer.get(f"/api/v1/tenders/{t['tender_id']}").status_code == 200
    r = viewer.post(f"/api/v1/tenders/{t['tender_id']}/documents", files={"file": ("a.pdf", pdf_bytes("v"), "application/pdf")})
    assert r.status_code == 403


def test_tender_contract_and_validation(app, org_a, contracts):
    c = login(app, org_a["users"]["desk"])
    t = new_tender(c)
    assert contracts.errors("tender", t) == []
    assert t["state"] == "draft"
    r = c.post("/api/v1/tenders", json={"title": ""})
    assert r.status_code == 422 and r.json()["code"] == "E_VALIDATION"
    page = c.get("/api/v1/tenders?limit=1").json()
    assert len(page["items"]) == 1


def test_organisation_isolation_api(app, org_a, org_b):
    a, b = login(app, org_a["users"]["desk"]), login(app, org_b["users"]["desk"])
    t = new_tender(a, "Secret tender of A")
    up = a.post(f"/api/v1/tenders/{t['tender_id']}/documents", files={"file": ("rfp.pdf", pdf_bytes("iso"), "application/pdf")},
                data={"doc_type": "rfp"}).json()
    assert b.get(f"/api/v1/tenders/{t['tender_id']}").status_code == 404
    assert all(x["tender_id"] != t["tender_id"] for x in b.get("/api/v1/tenders").json()["items"])
    assert b.get(f"/api/v1/document-versions/{up['document_version_id']}/content").status_code == 404
    assert b.post(f"/api/v1/tenders/{t['tender_id']}/jobs", json={"job_type": "parse_document"}).status_code == 404
    # B's worker cannot lease A's job.
    assert worker_client(app, org_b["worker_token"]).post("/api/v1/worker/jobs/lease",
                                                          json={"worker_id": "b", "capabilities": ["parse_document"]}).status_code == 204


def test_organisation_isolation_database(dbs, app, org_a):
    c = login(app, org_a["users"]["desk"])
    new_tender(c)
    eng = create_engine(dbs["app"])
    with eng.begin() as conn:      # tip_app without app.org_id sees nothing
        assert conn.execute(text("SELECT count(*) FROM tender")).scalar() == 0
        assert conn.execute(text("SELECT count(*) FROM app_user")).scalar() == 0
    with eng.begin() as conn:
        conn.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": org_a["org_id"]})
        assert conn.execute(text("SELECT count(*) FROM tender")).scalar() >= 1
        # Writing a row for another organisation is refused by the policy's WITH CHECK.
        try:
            conn.execute(text("INSERT INTO tender (organization_id, title) VALUES (gen_random_uuid(), 'x')"))
            raised = False
        except Exception:
            raised = True
    assert raised
