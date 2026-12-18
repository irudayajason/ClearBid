"""Sign-up, Google sign-in and two-step verification with a one-time code (D-017), sent by SMS or by email (D-019).

GET  /auth/options              what the sign-in screen offers (sign-up, Google, two-step, where codes go, password reset)
POST /auth/signup               name, email, password (and a mobile number when codes go by SMS); a code is sent
POST /auth/otp/verify           the code; completes sign-in or turns two-step on
POST /auth/otp/resend           a new code for the same challenge (30 s apart, 5 at most)
POST /auth/password/forgot      email codes only: a code to choose a new password (same answer whether or not the account exists)
POST /auth/password/reset       that code and the new password; every session of the account ends
POST /account/phone             a signed-in person adds or changes their mobile number (a code confirms it)
POST /account/email/verify      a signed-in person confirms their email address (a code is sent to it)
GET  /auth/google/start         to Google's consent screen (only when TIP_GOOGLE_CLIENT_ID and _SECRET are set)
GET  /auth/google/callback      back from Google; signs in, or asks for the mobile code first

Sign-up joins the deployment's organisation (TIP_SIGNUP_ORG, or the only one there is). The first account while the
organisation has no active administrator becomes administrator and manager; later ones are viewers until an administrator
gives them roles. Codes are 6 digits (or the fixed code), valid 5 minutes, 5 wrong tries end the challenge; only a hash is
stored. With codes by email, a Google sign-in needs no code: Google has just confirmed the same address.
"""
import base64
import hashlib
import json
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from ..audit import record
from ..db import one
from ..errors import ApiError
from ..mailer import MailError, mask_email, send_code as send_email
from ..security import SESSION_COOKIE, Principal, current_user_any, hash_password, new_token, token_hash
from ..sms import SmsError, mask, send_code as send_sms

router = APIRouter()
OTP_TTL = timedelta(minutes=5)
MAX_TRIES, MAX_SENDS, RESEND_GAP_S = 5, 5, 30
MAX_RESETS_PER_HOUR = 3
GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
OAUTH_COOKIE = "tip_oauth"
EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def normalize_phone(raw: str) -> str:
    """Indian 10-digit numbers get +91; anything else must already be in +<country><number> form."""
    d = re.sub(r"[\s\-()]", "", raw or "")
    if re.fullmatch(r"0?[6-9]\d{9}", d):
        d = "+91" + d[-10:]
    elif re.fullmatch(r"91[6-9]\d{9}", d):
        d = "+" + d
    if not re.fullmatch(r"\+\d{8,15}", d):
        raise ApiError(422, "E_VALIDATION", "Enter a mobile number like 98765 43210 or +44 7700 900123",
                       errors=[{"loc": ["phone"], "msg": "not a phone number"}])
    return d


def _code_hash(cid: str, code: str) -> str:
    return hashlib.sha256(f"{cid}:{code}".encode()).hexdigest()


def _fixed(s, channel: str) -> bool:
    return (s.sms_provider if channel == "sms" else s.email_provider) == "fixed"


def _echo(s, channel: str) -> bool:
    return (s.sms_provider == "console" and s.sms_dev_echo) if channel == "sms" else (s.email_provider == "console" and s.email_dev_echo)


def _new_code(s, channel: str) -> str:
    return s.otp_fixed_code if _fixed(s, channel) else f"{secrets.randbelow(10**6):06d}"


def _hint(channel: str, dest: str) -> str:
    return mask(dest) if channel == "sms" else mask_email(dest)


def _send(request: Request, channel: str, dest: str, code: str, purpose: str):
    s = request.app.state.settings
    try:
        if channel == "sms":
            send_sms(s, dest, code)
        else:
            send_email(s, dest, code, purpose)
    except SmsError as e:
        raise ApiError(502, "E_SMS_FAILED", "The code could not be sent by SMS", str(e))
    except MailError as e:
        raise ApiError(502, "E_EMAIL_FAILED", "The code could not be sent by email", str(e))


def _step(s, cid: str, channel: str, dest: str, purpose: str, code: str | None = None) -> dict:
    out = {"next": "otp", "challenge_id": cid, "channel": channel, "phone_hint": _hint(channel, dest),
           "expires_in": int(OTP_TTL.total_seconds()), "purpose": purpose}
    if code and _echo(s, channel):
        out["dev_code"] = code
    return out


def new_challenge(c, request: Request, org_id: str, user_id: str, purpose: str, dest: str, channel: str = "sms") -> dict:
    s = request.app.state.settings
    cid, code = str(uuid.uuid4()), _new_code(s, channel)
    c.execute(text("""INSERT INTO otp_challenge (id, organization_id, user_id, purpose, channel, phone, email, code_hash, expires_at)
                      VALUES (:i, :o, :u, :p, :ch, :ph, :em, :h, :x)"""),
              {"i": cid, "o": org_id, "u": user_id, "p": purpose, "ch": channel,
               "ph": dest if channel == "sms" else None, "em": dest if channel == "email" else None,
               "h": _code_hash(cid, code), "x": datetime.now(timezone.utc) + OTP_TTL})
    _send(request, channel, dest, code, purpose)
    return _step(s, cid, channel, dest, purpose, code)


def start_session(c, request: Request, response: Response, user_id: str, org_id: str, mfa_passed: bool, action: str = "auth.login"):
    s = request.app.state.settings
    token = new_token()
    c.execute(text("INSERT INTO user_session (token_hash, user_id, organization_id, expires_at, mfa_passed) VALUES (:h, :u, :o, :x, :m)"),
              {"h": token_hash(token), "u": user_id, "o": org_id, "m": mfa_passed,
               "x": datetime.now(timezone.utc) + timedelta(hours=s.session_hours)})
    record(c, org_id, ("user", str(user_id)), action, "app_user", user_id, after={"two_step": mfa_passed}, trace_id=request.state.trace_id)
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="strict", secure=s.cookie_secure,
                        max_age=s.session_hours * 3600, path="/")


def two_step_on(s, u) -> bool:
    """Whether this account passes a code at sign-in, by where codes go on this server."""
    return bool(u["email_verified_at"] if s.otp_channel == "email" else u["phone_verified_at"])


def after_password(c, request: Request, user_id: str, org_id: str, via: str = "password") -> Response:
    """Password (or Google) accepted. Codes by SMS: a verified mobile number means a code first; otherwise a session,
    limited to the two-step set-up when the deployment requires it. Codes by email: a code goes to the account's address
    when it is verified or two-step is required (entering it verifies the address); Google needs no code."""
    s = request.app.state.settings
    u = one(c, "SELECT email, phone, phone_verified_at, email_verified_at FROM app_user WHERE id = :u", u=user_id)
    if s.otp_channel == "email":
        if via == "google":
            c.execute(text("UPDATE app_user SET email_verified_at = now() WHERE id = :u AND email_verified_at IS NULL"), {"u": user_id})
            resp = Response(status_code=204)
            start_session(c, request, resp, user_id, org_id, mfa_passed=True)
            return resp
        if u["email_verified_at"] or s.mfa_required:
            out = new_challenge(c, request, org_id, user_id, "login" if u["email_verified_at"] else "enroll", u["email"], "email")
            record(c, org_id, ("user", str(user_id)), "auth.password_ok", "app_user", user_id, trace_id=request.state.trace_id)
            return JSONResponse(out)
        resp = Response(status_code=204)
        start_session(c, request, resp, user_id, org_id, mfa_passed=True)
        return resp
    if u and u["phone_verified_at"]:
        out = new_challenge(c, request, org_id, user_id, "login", u["phone"], "sms")
        record(c, org_id, ("user", str(user_id)), "auth.password_ok", "app_user", user_id, trace_id=request.state.trace_id)
        return JSONResponse(out)
    required = s.mfa_required
    resp: Response = JSONResponse({"next": "enroll"}) if required else Response(status_code=204)
    start_session(c, request, resp, user_id, org_id, mfa_passed=not required)
    return resp


@router.get("/auth/options")
def options(request: Request):
    s = request.app.state.settings
    email = s.otp_channel == "email"
    return {"signup": s.signup_enabled, "google": bool(s.google_client_id and s.google_client_secret),
            "two_step_required": s.mfa_required, "sms_provider": s.sms_provider,
            "sms_dev": s.sms_provider == "console" and s.sms_dev_echo,
            "otp_channel": s.otp_channel, "code_fixed": _fixed(s, s.otp_channel),
            "password_reset": email and s.email_provider != "fixed"}


class Signup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=254, pattern=EMAIL_RE)
    password: str = Field(min_length=12, max_length=200)
    phone: str | None = Field(default=None, max_length=24)     # needed when codes go by SMS


def _signup_org(request: Request) -> str:
    with request.app.state.db.anon() as c:
        org = one(c, "SELECT signup_org(:o) AS id", o=request.app.state.settings.signup_org)["id"]
    if not org:
        raise ApiError(409, "E_CONFLICT_STATE", "Sign-up is not set up on this server",
                       "Create the organisation with the admin command, or set TIP_SIGNUP_ORG when there are several.")
    return str(org)


def _create_user(c, request: Request, org: str, email: str, name: str, password_hash: str | None, google_sub: str | None,
                 phone: str | None) -> tuple[str, list[str]]:
    # The first account of an organisation without an active administrator becomes its administrator.
    first = not one(c, """SELECT 1 FROM app_user u JOIN user_role r ON r.user_id = u.id
                          WHERE r.role_code = 'admin' AND u.is_active LIMIT 1""")
    uid = one(c, """INSERT INTO app_user (organization_id, email, display_name, password_hash, google_sub, phone)
                    VALUES (:o, :e, :n, :h, :g, :p) RETURNING id""", o=org, e=email, n=name, h=password_hash, g=google_sub, p=phone)["id"]
    roles = ["admin", "manager"] if first else ["viewer"]
    for r in roles:
        c.execute(text("INSERT INTO user_role VALUES (:u, :r)"), {"u": uid, "r": r})
    record(c, org, ("user", str(uid)), "auth.signup", "app_user", uid,
           after={"roles": roles, "via": "google" if google_sub else "email"}, trace_id=request.state.trace_id)
    return str(uid), roles


@router.post("/auth/signup", status_code=201)
def signup(body: Signup, request: Request):
    s = request.app.state.settings
    if not s.signup_enabled:
        raise ApiError(403, "E_FORBIDDEN", "Self sign-up is turned off. Ask an administrator for an account.")
    by_sms = s.otp_channel == "sms"
    if by_sms and not (body.phone or "").strip():
        raise ApiError(422, "E_VALIDATION", "Enter your mobile number for the sign-in code", errors=[{"loc": ["phone"], "msg": "required"}])
    phone = normalize_phone(body.phone) if (body.phone or "").strip() else None
    email = body.email.strip().lower()
    with request.app.state.db.anon() as c:
        if one(c, "SELECT 1 AS x FROM auth_user_by_email(:e)", e=email):
            raise ApiError(409, "E_CONFLICT", "An account with this email already exists. Sign in instead.")
    org = _signup_org(request)
    with request.app.state.db.org(org) as c:
        uid, roles = _create_user(c, request, org, email, body.display_name.strip(), hash_password(body.password), None, phone)
        out = new_challenge(c, request, org, uid, "enroll", phone if by_sms else email, s.otp_channel)
    out["first_account"] = "admin" in roles
    return out


class OtpIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_id: str = Field(min_length=10, max_length=64)
    code: str = Field(default="", max_length=12)


def _challenge_org(request: Request, cid: str) -> str:
    with request.app.state.db.anon() as c:
        org = one(c, "SELECT auth_challenge_org(:i) AS o", i=cid)["o"]
    if not org:
        raise ApiError(410, "E_OTP_EXPIRED", "This code has expired. Start again.")
    return str(org)


def _take(c, request: Request, org: str, cid: str, code: str, purposes: tuple[str, ...]):
    """The challenge if the code is right (and marks it used), else (None, tries left) after counting the wrong try."""
    ch = one(c, "SELECT * FROM otp_challenge WHERE id::text = :i AND consumed_at IS NULL FOR UPDATE", i=cid)
    if not ch or ch["purpose"] not in purposes or ch["expires_at"] < datetime.now(timezone.utc):
        raise ApiError(410, "E_OTP_EXPIRED", "This code has expired. Start again.")
    if ch["attempts"] >= MAX_TRIES:
        raise ApiError(429, "E_RATE_LIMITED", "Too many wrong codes. Start again.")
    if not secrets.compare_digest(_code_hash(str(ch["id"]), code.strip()), ch["code_hash"]):
        c.execute(text("UPDATE otp_challenge SET attempts = attempts + 1 WHERE id = :i"), {"i": ch["id"]})
        record(c, org, ("user", str(ch["user_id"])), "auth.otp_wrong", "app_user", ch["user_id"], trace_id=request.state.trace_id)
        return None, MAX_TRIES - ch["attempts"] - 1
    c.execute(text("UPDATE otp_challenge SET consumed_at = now() WHERE id = :i"), {"i": ch["id"]})
    return ch, None


def _wrong(left: int | None):
    return ApiError(401, "E_OTP_WRONG", "That code is not right" + (f". {left} tries left." if left else ". Start again."))


@router.post("/auth/otp/verify", status_code=204)
def verify(body: OtpIn, request: Request):
    org = _challenge_org(request, body.challenge_id)
    with request.app.state.db.org(org) as c:
        ch, left = _take(c, request, org, body.challenge_id, body.code, ("login", "enroll"))
        if ch:
            resp = Response(status_code=204)
            if ch["purpose"] == "enroll":
                if ch["channel"] == "email":
                    c.execute(text("UPDATE app_user SET email_verified_at = now() WHERE id = :u"), {"u": ch["user_id"]})
                    shown = mask_email(ch["email"])
                else:
                    c.execute(text("UPDATE app_user SET phone = :p, phone_verified_at = now() WHERE id = :u"), {"p": ch["phone"], "u": ch["user_id"]})
                    shown = mask(ch["phone"])
                record(c, org, ("user", str(ch["user_id"])), "auth.two_step_on", "app_user", ch["user_id"],
                       after={"channel": ch["channel"], "to": shown}, trace_id=request.state.trace_id)
                token = request.cookies.get(SESSION_COOKIE)
                same = token and c.execute(text("UPDATE user_session SET mfa_passed = true WHERE token_hash = :h AND user_id = :u"),
                                           {"h": token_hash(token), "u": ch["user_id"]}).rowcount
                if not same:
                    start_session(c, request, resp, ch["user_id"], org, True)
            else:
                start_session(c, request, resp, ch["user_id"], org, True)
            return resp
    raise _wrong(left)


@router.post("/auth/otp/resend")
def resend(body: OtpIn, request: Request):
    org = _challenge_org(request, body.challenge_id)
    s = request.app.state.settings
    with request.app.state.db.org(org) as c:
        ch = one(c, "SELECT *, extract(epoch FROM now() - last_sent_at) AS gap FROM otp_challenge WHERE id::text = :i FOR UPDATE",
                 i=body.challenge_id)
        if ch["sends"] >= MAX_SENDS:
            raise ApiError(429, "E_RATE_LIMITED", "No more codes can be sent for this sign-in. Start again later.")
        if ch["gap"] < RESEND_GAP_S:
            raise ApiError(429, "E_RATE_LIMITED", f"Wait {int(RESEND_GAP_S - ch['gap']) + 1} seconds before asking for another code.")
        channel = ch["channel"]
        dest = ch["phone"] if channel == "sms" else ch["email"]
        code = _new_code(s, channel)
        c.execute(text("""UPDATE otp_challenge SET code_hash = :h, sends = sends + 1, attempts = 0, last_sent_at = now(), expires_at = :x
                          WHERE id = :i"""), {"h": _code_hash(str(ch["id"]), code), "x": datetime.now(timezone.utc) + OTP_TTL, "i": ch["id"]})
        _send(request, channel, dest, code, ch["purpose"])
    return _step(s, body.challenge_id, channel, dest, ch["purpose"], code)


# ---------------------------------------------------------------- password reset by an emailed code (D-019)

class ForgotIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254, pattern=EMAIL_RE)


@router.post("/auth/password/forgot")
def forgot(body: ForgotIn, request: Request):
    """The same answer whether or not the address has an account, so the screen does not say who is registered."""
    s = request.app.state.settings
    if s.otp_channel != "email" or s.email_provider == "fixed":
        raise ApiError(404, "E_NOT_FOUND", "Password reset by email is not set up on this server. Ask an administrator for a new password.")
    email = body.email.strip().lower()
    with request.app.state.db.anon() as c:
        u = one(c, "SELECT * FROM auth_user_by_email(:e)", e=email)
    if u and u["is_active"]:
        org = str(u["organization_id"])
        with request.app.state.db.org(org) as c:
            recent = one(c, """SELECT count(*) AS n FROM otp_challenge WHERE user_id = :u AND purpose = 'reset'
                               AND created_at > now() - interval '1 hour'""", u=u["id"])["n"]
            if recent < MAX_RESETS_PER_HOUR:
                out = new_challenge(c, request, org, str(u["id"]), "reset", email, "email")
                record(c, org, ("user", str(u["id"])), "auth.reset_requested", "app_user", u["id"], trace_id=request.state.trace_id)
                return out
    return _step(s, str(uuid.uuid4()), "email", email, "reset")


class ResetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_id: str = Field(min_length=10, max_length=64)
    code: str = Field(default="", max_length=12)
    password: str = Field(min_length=12, max_length=200)


@router.post("/auth/password/reset", status_code=204)
def reset(body: ResetIn, request: Request):
    org = _challenge_org(request, body.challenge_id)
    with request.app.state.db.org(org) as c:
        ch, left = _take(c, request, org, body.challenge_id, body.code, ("reset",))
        if ch:
            c.execute(text("""UPDATE app_user SET password_hash = :h, email_verified_at = coalesce(email_verified_at, now())
                              WHERE id = :u"""), {"h": hash_password(body.password), "u": ch["user_id"]})
            c.execute(text("DELETE FROM user_session WHERE user_id = :u"), {"u": ch["user_id"]})
            record(c, org, ("user", str(ch["user_id"])), "auth.password_reset", "app_user", ch["user_id"], trace_id=request.state.trace_id)
            return Response(status_code=204)
    raise _wrong(left)


# ---------------------------------------------------------------- a signed-in person sets up two-step

class PhoneIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phone: str = Field(min_length=8, max_length=24)


@router.post("/account/phone")
def add_phone(body: PhoneIn, request: Request, p: Principal = Depends(current_user_any)):
    phone = normalize_phone(body.phone)
    with request.app.state.db.org(p.org_id) as c:
        return new_challenge(c, request, p.org_id, p.user_id, "enroll", phone, "sms")


@router.post("/account/email/verify")
def verify_email(request: Request, p: Principal = Depends(current_user_any)):
    with request.app.state.db.org(p.org_id) as c:
        u = one(c, "SELECT email FROM app_user WHERE id = :u", u=p.user_id)
        return new_challenge(c, request, p.org_id, p.user_id, "enroll", u["email"], "email")


# ---------------------------------------------------------------- Google (OpenID Connect, authorization code flow)

def _google(request: Request):
    s = request.app.state.settings
    if not (s.google_client_id and s.google_client_secret):
        raise ApiError(404, "E_NOT_FOUND", "Google sign-in is not set up on this server")
    return s, f"{s.public_url}/api/v1/auth/google/callback"


@router.get("/auth/google/start")
def google_start(request: Request):
    s, redirect = _google(request)
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    url = GOOGLE_AUTH + "?" + urlencode({"client_id": s.google_client_id, "redirect_uri": redirect, "response_type": "code",
                                         "scope": "openid email profile", "state": state, "nonce": nonce, "prompt": "select_account"})
    resp = RedirectResponse(url, status_code=302)
    resp.set_cookie(OAUTH_COOKIE, f"{state}.{nonce}", httponly=True, samesite="lax", secure=s.cookie_secure, max_age=600,
                    path="/api/v1/auth/google")
    return resp


def _claims(id_token: str) -> dict:
    # Received straight from Google's token endpoint over TLS, so the TLS check stands in for the signature check
    # (OpenID Connect Core 3.1.3.7, item 6). Issuer, audience, expiry and nonce are still checked below.
    part = id_token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


@router.get("/auth/google/callback")
def google_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    s, redirect = _google(request)
    home = s.public_url + "/"
    fail = lambda why: RedirectResponse(home + "?" + urlencode({"signin_error": why}), status_code=302)   # noqa: E731
    saved = request.cookies.get(OAUTH_COOKIE, "")
    if error or not code or "." not in saved or not secrets.compare_digest(saved.split(".")[0], state):
        return fail("Google sign-in was cancelled or expired. Try again.")
    nonce = saved.split(".", 1)[1]
    try:
        r = httpx.post(GOOGLE_TOKEN, data={"code": code, "client_id": s.google_client_id, "client_secret": s.google_client_secret,
                                           "redirect_uri": redirect, "grant_type": "authorization_code"}, timeout=15)
        tok = r.json() if r.status_code == 200 else {}
    except httpx.HTTPError:
        tok = {}
    if "id_token" not in tok:
        return fail("Google did not confirm the sign-in. Try again.")
    cl = _claims(tok["id_token"])
    if (cl.get("iss") not in ("accounts.google.com", "https://accounts.google.com") or cl.get("aud") != s.google_client_id
            or cl.get("exp", 0) < datetime.now(timezone.utc).timestamp() or cl.get("nonce") != nonce
            or not cl.get("email_verified") or not cl.get("email") or not cl.get("sub")):
        return fail("The Google answer could not be checked. Try again.")
    email, sub = cl["email"].strip().lower(), cl["sub"]
    with request.app.state.db.anon() as c:
        u = one(c, "SELECT * FROM auth_user_by_google(:s)", s=sub) or one(c, "SELECT * FROM auth_user_by_email(:e)", e=email)
    if u and not u["is_active"]:
        return fail("This account is switched off. Ask an administrator.")
    if u:
        org, uid = str(u["organization_id"]), str(u["id"])
        with request.app.state.db.org(org) as c:
            c.execute(text("UPDATE app_user SET google_sub = :s WHERE id = :u AND google_sub IS NULL"), {"s": sub, "u": uid})
            out = after_password(c, request, uid, org, via="google")
    else:
        if not s.signup_enabled:
            return fail("No account uses this Google address. Ask an administrator for one.")
        try:
            org = _signup_org(request)
        except ApiError as e:
            return fail(e.title)
        with request.app.state.db.org(org) as c:
            uid, _ = _create_user(c, request, org, email, (cl.get("name") or email.split("@")[0])[:200], None, sub, None)
            out = after_password(c, request, uid, org, via="google")
    if isinstance(out, JSONResponse) and b'"challenge_id"' in out.body:
        data = json.loads(out.body)
        q = {"otp": data["challenge_id"], "hint": data["phone_hint"]}
        if data.get("dev_code"):
            q["dev"] = data["dev_code"]
        resp = RedirectResponse(home + "?" + urlencode(q), status_code=302)
    else:
        resp = RedirectResponse(home, status_code=302)
        for k, v in out.raw_headers:
            if k == b"set-cookie":
                resp.raw_headers.append((k, v))
    resp.delete_cookie(OAUTH_COOKIE, path="/api/v1/auth/google")
    return resp
