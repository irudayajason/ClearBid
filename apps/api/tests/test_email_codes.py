"""D-019 (contract 1.16.0): one-time codes by email, a verified address, password reset by an emailed code, and Google
sign-up stored in the database without a code."""
import base64
import dataclasses
import json
import logging
import smtplib
import uuid
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import PASSWORD, ROOT, make_org
from tip_api import mailer
from tip_api.config import Settings
from tip_api.main import create_app


@pytest.fixture
def org(owner):
    return make_org(owner, {"admin": ["admin"], "desk": ["bid_desk"]})


def _app(dbs, **kw):
    s = Settings(app_dsn=dbs["app"], storage_dir=dbs["storage"], contracts_dir=ROOT / "contracts", lease_seconds=300)
    return create_app(dataclasses.replace(s, otp_channel="email", email_provider="console", email_dev_echo=True, **kw))


def _verify(c, step, code=None):
    return c.post("/api/v1/auth/otp/verify", json={"challenge_id": step["challenge_id"], "code": code or step["dev_code"]})


def test_signup_needs_no_phone_and_the_emailed_code_verifies_the_address(dbs, owner, org):
    a = _app(dbs, signup_org=org["org_id"])
    c = TestClient(a)
    opts = c.get("/api/v1/auth/options").json()
    assert opts["otp_channel"] == "email" and opts["password_reset"] and not opts["code_fixed"]
    email = f"new-{uuid.uuid4().hex[:6]}@example.test"
    ch = c.post("/api/v1/auth/signup", json={"display_name": "New Person", "email": email, "password": "a-long-password-1"}).json()
    assert ch["channel"] == "email" and ch["purpose"] == "enroll" and ch["phone_hint"].endswith("@example.test")
    assert email.split("@")[0] not in ch["phone_hint"]                              # the address is masked
    assert _verify(c, ch).status_code == 204
    me = c.get("/api/v1/users/me").json()
    assert me["email_verified"] and me["two_step"]["enabled"] and me["two_step"]["channel"] == "email" and me["roles"] == ["viewer"]
    with owner.begin() as x:
        assert x.execute(text("SELECT email_verified_at IS NOT NULL FROM app_user WHERE email = :e"), {"e": email}).scalar_one()
    # next sign-in: password, then a code to the same address
    c2 = TestClient(a)
    step = c2.post("/api/v1/auth/login", json={"email": email, "password": "a-long-password-1"}).json()
    assert step["next"] == "otp" and step["purpose"] == "login" and step["channel"] == "email"
    assert c2.get("/api/v1/users/me").status_code == 401
    assert _verify(c2, step).status_code == 204 and c2.get("/api/v1/tenders").status_code == 200


def test_an_unverified_account_gets_a_code_when_two_step_is_required(dbs, org):
    c = TestClient(_app(dbs, mfa_required=True))
    step = c.post("/api/v1/auth/login", json={"email": org["users"]["desk"], "password": PASSWORD}).json()
    assert step["next"] == "otp" and step["purpose"] == "enroll"                    # no limited session, just the code
    assert _verify(c, step).status_code == 204
    me = c.get("/api/v1/users/me").json()
    assert me["two_step"]["enabled"] and not me["two_step"]["pending"] and me["permissions"]
    users = c.get("/api/v1/users").json() if "user.manage" in me["permissions"] else None
    assert users is None or any(u["two_step"] for u in users)


def test_password_reset_by_emailed_code_ends_every_session(dbs, org):
    a = _app(dbs)
    email = org["users"]["admin"]
    old = TestClient(a)
    assert old.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).status_code == 204
    c = TestClient(a)
    step = c.post("/api/v1/auth/password/forgot", json={"email": email}).json()
    assert step["purpose"] == "reset" and step["dev_code"]
    # a reset code is not a sign-in code
    assert _verify(c, step).status_code == 410
    new = "a-brand-new-password-2"
    bad = c.post("/api/v1/auth/password/reset", json={"challenge_id": step["challenge_id"], "code": "000000" if step["dev_code"] != "000000" else "111111", "password": new})
    assert bad.status_code == 401
    assert c.post("/api/v1/auth/password/reset", json={"challenge_id": step["challenge_id"], "code": step["dev_code"], "password": new}).status_code == 204
    assert old.get("/api/v1/users/me").status_code == 401                          # signed out everywhere
    assert TestClient(a).post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).status_code == 401
    step = TestClient(a).post("/api/v1/auth/login", json={"email": email, "password": new}).json()
    assert step["next"] == "otp"                                                    # the reset verified the address
    # a used reset code cannot be replayed
    assert c.post("/api/v1/auth/password/reset", json={"challenge_id": step["challenge_id"], "code": step["dev_code"], "password": new}).status_code == 410


def test_forgot_password_does_not_say_who_has_an_account_and_is_limited(dbs, org):
    a = _app(dbs)
    c = TestClient(a)
    nobody = c.post("/api/v1/auth/password/forgot", json={"email": "nobody@example.test"})
    assert nobody.status_code == 200 and set(nobody.json()) == {"next", "challenge_id", "channel", "phone_hint", "expires_in", "purpose"}
    assert c.post("/api/v1/auth/password/reset", json={"challenge_id": nobody.json()["challenge_id"], "code": "123456",
                                                        "password": "a-long-password-3"}).status_code == 410
    sent = [c.post("/api/v1/auth/password/forgot", json={"email": org["users"]["desk"]}).json() for _ in range(4)]
    assert all("dev_code" in s for s in sent[:3]) and "dev_code" not in sent[3]     # three an hour, then silence
    # not offered when codes go by SMS
    sms = TestClient(create_app(Settings(app_dsn=dbs["app"], storage_dir=dbs["storage"], contracts_dir=ROOT / "contracts")))
    assert sms.get("/api/v1/auth/options").json()["password_reset"] is False
    assert sms.post("/api/v1/auth/password/forgot", json={"email": org["users"]["desk"]}).status_code == 404


def test_smtp_sends_a_masked_logged_message_and_explains_a_refused_login(monkeypatch, caplog):
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            sent["host"] = (host, port)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context):
            sent["tls"] = True

        def login(self, user, pw):
            if pw == "wrong":
                raise smtplib.SMTPAuthenticationError(535, b"bad")
            sent["user"] = user

        def send_message(self, m):
            sent["msg"] = m

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    s = Settings(app_dsn="x", storage_dir=ROOT, contracts_dir=ROOT, email_provider="smtp", smtp_host="smtp.gmail.com",
                 smtp_user="desk@example.test", smtp_password="app-pass", smtp_from="desk@example.test")
    with caplog.at_level(logging.INFO):
        mailer.send_code(s, "person@example.test", "482913", "login")
    assert sent["tls"] and sent["host"] == ("smtp.gmail.com", 587) and sent["msg"]["To"] == "person@example.test"
    assert "482913" in sent["msg"]["Subject"] and "482913" not in caplog.text and "person@" not in caplog.text
    with pytest.raises(mailer.MailError, match="refused the login"):
        mailer.send_code(dataclasses.replace(s, smtp_password="wrong"), "person@example.test", "482913", "login")
    with pytest.raises(RuntimeError, match="TIP_SMTP_HOST"):
        create_app(dataclasses.replace(s, otp_channel="email", smtp_host=None))


def _id_token(claims: dict) -> str:
    enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")   # noqa: E731
    return f"{enc({'alg': 'RS256'})}.{enc(claims)}.sig"


def test_google_sign_up_is_stored_verified_and_needs_no_code(dbs, owner, org, monkeypatch):
    a = _app(dbs, signup_org=org["org_id"], mfa_required=True, google_client_id="cid.apps.googleusercontent.com", google_client_secret="s")
    c = TestClient(a)
    start = c.get("/api/v1/auth/google/start", follow_redirects=False)
    q = parse_qs(urlparse(start.headers["location"]).query)
    email, sub = f"g-{uuid.uuid4().hex[:6]}@gmail.test", "google-" + uuid.uuid4().hex
    claims = {"iss": "https://accounts.google.com", "aud": "cid.apps.googleusercontent.com", "exp": 4102444800,
              "nonce": q["nonce"][0], "email": email, "email_verified": True, "sub": sub, "name": "Gee Person"}
    monkeypatch.setattr(httpx, "post", lambda url, **kw: httpx.Response(200, json={"id_token": _id_token(claims)}))
    back = c.get(f"/api/v1/auth/google/callback?code=abc&state={q['state'][0]}", follow_redirects=False)
    assert back.status_code == 302 and "otp=" not in back.headers["location"] and "signin_error" not in back.headers["location"]
    me = c.get("/api/v1/users/me").json()
    assert me["google_linked"] and me["email_verified"] and me["display_name"] == "Gee Person" and me["permissions"]
    with owner.begin() as x:
        row = x.execute(text("SELECT google_sub, password_hash, organization_id::text FROM app_user WHERE email = :e"), {"e": email}).one()
    assert row[0] == sub and row[1] is None and row[2] == org["org_id"]
