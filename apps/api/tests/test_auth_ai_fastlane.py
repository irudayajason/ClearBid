"""D-016 and D-017 (contract 1.14.0): AI provider settings with a write-only key, the upload fast lane, and sign-in with
sign-up and a mobile one-time code."""
import dataclasses
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import PASSWORD, login, make_org, pdf_bytes, worker_client
from helpers import submit
from tip_api.main import create_app

KEY = "sk_test_" + uuid.uuid4().hex


@pytest.fixture
def org(owner):
    return make_org(owner, {"admin": ["admin"], "desk": ["bid_desk"], "steward": ["ai_steward"]},
                    worker_caps=("triage_document", "parse_document", "extract_requirements"))


def test_ai_key_is_write_only_encrypted_and_reaches_only_the_worker(app, owner, org):
    a = login(app, org["users"]["admin"])
    assert a.get("/api/v1/ai-settings").json()["provider"] == "ollama"
    r = a.put("/api/v1/ai-settings", json={"provider": "sarvam", "model": "sarvam-105b"})
    assert r.status_code == 422                                    # a remote provider needs a key
    r = a.put("/api/v1/ai-settings", json={"provider": "sarvam", "model": "sarvam-105b", "api_key": KEY, "parallel": 6})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["key_set"] and body["key_hint"] == "…" + KEY[-4:] and KEY not in r.text
    assert body["base_url"] == "https://api.sarvam.ai/v1"
    # stored encrypted, never in the audit trail
    with owner.begin() as c:
        enc = c.execute(text("SELECT api_key_enc FROM ai_setting WHERE organization_id = :o"), {"o": org["org_id"]}).scalar_one()
        audit = c.execute(text("SELECT after::text FROM audit_event WHERE action = 'ai.settings_change' AND organization_id = :o"),
                          {"o": org["org_id"]}).scalars().all()
    assert KEY not in enc and audit and all(KEY not in x for x in audit)
    # an empty key keeps the stored one
    assert a.put("/api/v1/ai-settings", json={"provider": "sarvam", "model": "sarvam-105b", "use_for_compliance": False, "parallel": 6}).json()["key_set"]
    # http is refused for a remote service
    assert a.put("/api/v1/ai-settings", json={"provider": "groq", "model": "x", "base_url": "http://evil.test", "api_key": KEY}).status_code == 422
    # the steward may configure, the bid desk may not
    assert login(app, org["users"]["steward"]).get("/api/v1/ai-settings").status_code == 200
    assert login(app, org["users"]["desk"]).get("/api/v1/ai-settings").status_code == 403
    w = worker_client(app, org["worker_token"]).get("/api/v1/worker/ai-config").json()
    assert w["provider"] == "sarvam" and w["api_key"] == KEY and w["parallel"] == 6


def test_fast_lane_sorts_fills_empty_tender_fields_and_mark_as_wins(dbs, owner, org):
    fast = create_app(dataclasses.replace(_settings(dbs), fast_lane=True))
    d = login(fast, org["users"]["desk"])
    t = d.post("/api/v1/tenders", json={"title": "New tender", "portal": "gem", "title_auto": True}).json()
    v = d.post(f"/api/v1/tenders/{t['tender_id']}/documents", files={"file": ("bid.pdf", pdf_bytes("fl"), "application/pdf")},
               data={"doc_type": "auto"}).json()
    vid = v["document_version_id"]
    rows = d.get(f"/api/v1/tenders/{t['tender_id']}/document-summaries").json()
    assert rows[0]["type_source"] == "pending" and rows[0]["summary"] is None
    summary = {"document_version_id": vid, "tender_id": t["tender_id"], "pages_total": 4, "pages_read": 4, "detected_type": "bid_document",
               "type_basis": "rules", "type_reason": "GeM bid layout", "ai_note": None, "run_id": str(uuid.uuid4()),
               "facts": [{"field": "reference", "label": "Bid Number", "value": "GEM/2026/B/99", "normalized": None, "page": 1, "quote": "Bid Number: GEM/2026/B/99"},
                         {"field": "submission_at", "label": "Bid End Date/Time", "value": "20-07-2026 15:00:00", "normalized": "2026-07-20T15:00:00",
                          "page": 1, "quote": "Bid End Date/Time 20-07-2026 15:00:00"},
                         {"field": "title", "label": "Item Category", "value": "Data privacy platform", "normalized": None, "page": 1,
                          "quote": "Item Category Data privacy platform"}],
               "ai_summary": {"text": "A GeM bid.", "key_points": ["x"], "provider": "sarvam", "model": "sarvam-105b", "generated_at": "2026-12-04T10:00:00Z"}}
    job = submit(fast, org, {"document_summary": summary}, job_type="triage_document")      # the fast lane is leased first
    assert job["job_type"] == "triage_document"
    tt = d.get(f"/api/v1/tenders/{t['tender_id']}").json()
    assert tt["reference"] == "GEM/2026/B/99" and tt["title"] == "Data privacy platform"
    assert tt["submission_at"].startswith("2026-07-20T09:30:00")                              # 15:00 IST
    rows = d.get(f"/api/v1/tenders/{t['tender_id']}/document-summaries").json()
    assert rows[0]["doc_type"] == "bid_document" and rows[0]["type_source"] == "detected" and rows[0]["summary"]["ai_summary"]
    # a person's choice wins, and a later fast-lane result does not undo it
    assert d.post(f"/api/v1/document-versions/{vid}/type", json={"doc_type": "rfp"}).status_code == 200
    from tip_api.routers import fastlane
    with fast.state.db.org(org["org_id"]) as c:
        j = dict(c.execute(text("SELECT * FROM job WHERE id = :i"), {"i": job["job_id"]}).mappings().one())
        fastlane.apply_summary(c, j, summary, summary["run_id"], {vid})
    assert d.get(f"/api/v1/tenders/{t['tender_id']}/documents").json()[0]["doc_type"] == "rfp"
    # a viewer cannot mark
    assert d.post(f"/api/v1/document-versions/{vid}/type", json={"doc_type": "nonsense"}).status_code == 422


def _settings(dbs):
    from conftest import ROOT
    from tip_api.config import Settings
    return Settings(app_dsn=dbs["app"], storage_dir=dbs["storage"], contracts_dir=ROOT / "contracts", lease_seconds=300)


def _otp_app(dbs, **kw):
    return create_app(dataclasses.replace(_settings(dbs), mfa_required=True, sms_dev_echo=True, **kw))


def test_two_step_login_with_mobile_code(dbs, owner, org):
    a = _otp_app(dbs)
    c = TestClient(a)
    email = org["users"]["desk"]
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200 and r.json() == {"next": "enroll"}               # no phone yet: a limited session
    me = c.get("/api/v1/users/me").json()
    assert me["two_step"]["pending"] and me["permissions"] == []
    assert c.get("/api/v1/tenders").json()["code"] == "E_MFA_REQUIRED"
    ch = c.post("/api/v1/account/phone", json={"phone": "98765 43210"}).json()
    assert ch["phone_hint"].startswith("+91") and "43210" not in ch["phone_hint"][:-4]
    bad = c.post("/api/v1/auth/otp/verify", json={"challenge_id": ch["challenge_id"], "code": "000000" if ch["dev_code"] != "000000" else "111111"})
    assert bad.status_code == 401 and bad.json()["code"] == "E_OTP_WRONG"
    assert c.post("/api/v1/auth/otp/verify", json={"challenge_id": ch["challenge_id"], "code": ch["dev_code"]}).status_code == 204
    assert c.get("/api/v1/tenders").status_code == 200                          # same session, now passed
    # next sign-in: password, then the code
    c2 = TestClient(a)
    r = c2.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    step = r.json()
    assert step["next"] == "otp" and step["purpose"] == "login" and "tip_session" not in r.cookies
    assert c2.get("/api/v1/users/me").status_code == 401
    assert c2.post("/api/v1/auth/otp/verify", json={"challenge_id": step["challenge_id"], "code": step["dev_code"]}).status_code == 204
    assert c2.get("/api/v1/users/me").json()["two_step"]["enabled"]
    # a used code cannot be replayed
    assert c2.post("/api/v1/auth/otp/verify", json={"challenge_id": step["challenge_id"], "code": step["dev_code"]}).status_code == 410


def test_five_wrong_codes_end_the_challenge(dbs, org):
    c = TestClient(_otp_app(dbs))
    c.post("/api/v1/auth/login", json={"email": org["users"]["admin"], "password": PASSWORD})
    ch = c.post("/api/v1/account/phone", json={"phone": "+447700900123"}).json()
    wrong = "123456" if ch["dev_code"] != "123456" else "654321"
    for _ in range(5):
        assert c.post("/api/v1/auth/otp/verify", json={"challenge_id": ch["challenge_id"], "code": wrong}).status_code == 401
    assert c.post("/api/v1/auth/otp/verify", json={"challenge_id": ch["challenge_id"], "code": ch["dev_code"]}).status_code == 429


def test_signup_joins_the_named_org_as_viewer(dbs, owner, org):
    a = _otp_app(dbs, signup_org=org["org_id"])
    c = TestClient(a)
    email = f"new-{uuid.uuid4().hex[:6]}@example.test"
    assert c.post("/api/v1/auth/signup", json={"display_name": "New", "email": email, "password": "short", "phone": "9876543210"}).status_code == 422
    ch = c.post("/api/v1/auth/signup", json={"display_name": "New Person", "email": email, "password": "a-long-password-1", "phone": "9876543210"}).json()
    assert ch["purpose"] == "enroll" and not ch["first_account"]
    assert c.post("/api/v1/auth/signup", json={"display_name": "Again", "email": email, "password": "a-long-password-1",
                                               "phone": "9876543210"}).status_code == 409
    assert c.post("/api/v1/auth/otp/verify", json={"challenge_id": ch["challenge_id"], "code": ch["dev_code"]}).status_code == 204
    me = c.get("/api/v1/users/me").json()
    assert me["roles"] == ["viewer"] and me["two_step"]["enabled"]
    assert TestClient(a).get("/api/v1/auth/options").json()["signup"] is True


def test_signup_is_refused_when_switched_off_and_google_is_hidden_without_keys(dbs):
    a = create_app(dataclasses.replace(_settings(dbs), signup_enabled=False))
    c = TestClient(a)
    assert c.post("/api/v1/auth/signup", json={"display_name": "X", "email": "x@example.test", "password": "a-long-password-1",
                                               "phone": "9876543210"}).status_code == 403
    assert c.get("/api/v1/auth/options").json()["google"] is False
    assert c.get("/api/v1/auth/google/start", follow_redirects=False).status_code == 404
    a2 = create_app(dataclasses.replace(_settings(dbs), google_client_id="cid.apps.googleusercontent.com", google_client_secret="s"))
    r = TestClient(a2).get("/api/v1/auth/google/start", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].startswith("https://accounts.google.com/") and "tip_oauth" in r.cookies
    bad = TestClient(a2).get("/api/v1/auth/google/callback?code=x&state=forged", follow_redirects=False)
    assert bad.status_code == 302 and "signin_error" in bad.headers["location"]


def test_fixed_code_is_never_shown_and_must_be_valid(dbs, owner, org):
    with pytest.raises(RuntimeError, match="4 to 8 digits"):
        _otp_app(dbs, sms_provider="fixed", otp_fixed_code="12ab")
    a = _otp_app(dbs, sms_provider="fixed", otp_fixed_code="12345")
    c = TestClient(a)
    assert c.get("/api/v1/auth/options").json()["sms_dev"] is False
    c.post("/api/v1/auth/login", json={"email": org["users"]["steward"], "password": PASSWORD})
    ch = c.post("/api/v1/account/phone", json={"phone": "98765 43211"}).json()
    assert "dev_code" not in ch and "12345" not in str(ch)
    assert c.post("/api/v1/auth/otp/verify", json={"challenge_id": ch["challenge_id"], "code": "54321"}).status_code == 401
    assert c.post("/api/v1/auth/otp/verify", json={"challenge_id": ch["challenge_id"], "code": "12345"}).status_code == 204
    c2 = TestClient(a)
    step = c2.post("/api/v1/auth/login", json={"email": org["users"]["steward"], "password": PASSWORD}).json()
    assert step["next"] == "otp" and "dev_code" not in step
    assert c2.post("/api/v1/auth/otp/verify", json={"challenge_id": step["challenge_id"], "code": "12345"}).status_code == 204
