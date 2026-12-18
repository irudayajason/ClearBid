import pytest
from sqlalchemy import create_engine, text

from conftest import login, pdf_bytes
from test_identity_and_isolation import new_tender


def upload(c, tid, data, name="rfp.pdf", **form):
    return c.post(f"/api/v1/tenders/{tid}/documents", files={"file": (name, data, "application/pdf")}, data=form)


def test_upload_versions_and_dedupe(app, org_a, contracts):
    c = login(app, org_a["users"]["desk"])
    t = new_tender(c)
    r = upload(c, t["tender_id"], pdf_bytes("v1"), doc_type="rfp")
    assert r.status_code == 201, r.text
    v1 = r.json()
    assert contracts.errors("document-metadata", v1) == [] and v1["version_no"] == 1
    again = upload(c, t["tender_id"], pdf_bytes("v1"))
    assert again.status_code == 200 and again.json()["document_version_id"] == v1["document_version_id"]
    v2 = upload(c, t["tender_id"], pdf_bytes("v2"), supersedes_version_id=v1["document_version_id"]).json()
    assert v2["version_no"] == 2 and v2["document_id"] == v1["document_id"] and v2["supersedes_version_id"] == v1["document_version_id"]
    assert c.get(f"/api/v1/document-versions/{v1['document_version_id']}/content").content == pdf_bytes("v1")
    jobs = c.get(f"/api/v1/tenders/{t['tender_id']}/jobs").json()
    assert len(jobs) == 2 and all(contracts.errors("processing-status", j) == [] for j in jobs)
    assert c.get(f"/api/v1/tenders/{t['tender_id']}").json()["state"] == "processing"


@pytest.mark.parametrize("data,name,status,code", [
    (b"hello world", "a.txt", 415, "E_UNSUPPORTED_TYPE"),
    (b"%PDF-1.4\nno end marker", "a.pdf", 422, "E_CORRUPT"),
    (b"%PDF-1.4\n/Encrypt 5 0 R\n%%EOF", "a.pdf", 422, "E_ENCRYPTED"),
    (b"PK\x03\x04zipdata", "a.zip", 415, "E_UNSAFE_ARCHIVE"),
])
def test_rejected_uploads(app, org_a, data, name, status, code):
    c = login(app, org_a["users"]["desk"])
    t = new_tender(c)
    r = upload(c, t["tender_id"], data, name)
    assert (r.status_code, r.json()["code"]) == (status, code)


def test_document_versions_are_immutable(dbs, app, org_a):
    c = login(app, org_a["users"]["desk"])
    t = new_tender(c)
    v = upload(c, t["tender_id"], pdf_bytes("imm")).json()
    eng = create_engine(dbs["app"])
    for sql in ["UPDATE document_version SET filename = 'x' WHERE id = :v", "DELETE FROM document_version WHERE id = :v"]:
        with pytest.raises(Exception):
            with eng.begin() as conn:
                conn.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": org_a["org_id"]})
                conn.execute(text(sql), {"v": v["document_version_id"]})


def test_audit_chain_append_only_and_tamper_evident(dbs, owner, app, org_a):
    c = login(app, org_a["users"]["desk"])
    t = new_tender(c)
    upload(c, t["tender_id"], pdf_bytes("audit"))
    m = login(app, org_a["users"]["manager"])
    assert m.get("/api/v1/audit/verify").json()["ok"] is True
    assert c.get("/api/v1/audit/verify").status_code == 403      # bid desk may not read audit
    with pytest.raises(Exception):
        with create_engine(dbs["app"]).begin() as conn:
            conn.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": org_a["org_id"]})
            conn.execute(text("DELETE FROM audit_event"))
    with owner.begin() as conn:       # a privileged tamper bypassing the trigger is still detected
        conn.execute(text("ALTER TABLE audit_event DISABLE TRIGGER audit_immutable"))
        conn.execute(text("UPDATE audit_event SET action = 'tampered' WHERE id = (SELECT min(id) FROM audit_event WHERE organization_id = :o)"),
                     {"o": org_a["org_id"]})
        conn.execute(text("ALTER TABLE audit_event ENABLE TRIGGER audit_immutable"))
    v = m.get("/api/v1/audit/verify").json()
    assert v["ok"] is False and v["broken_at"] is not None


def test_logs_do_not_contain_document_content(app, org_a, caplog):
    c = login(app, org_a["users"]["desk"])
    t = new_tender(c, "Confidential title XYZ-SECRET")
    caplog.set_level("INFO", logger="tip.api")
    upload(c, t["tender_id"], pdf_bytes("CONTENT-SECRET"), name="confidential-name.pdf")
    c.get(f"/api/v1/tenders/{t['tender_id']}")
    text_ = caplog.text
    assert "CONTENT-SECRET" not in text_ and "confidential-name" not in text_ and t["tender_id"] not in text_
