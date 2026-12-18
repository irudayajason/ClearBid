"""P8 (decision D-015): login rate limit and security headers."""
import pytest
from fastapi.testclient import TestClient

from conftest import PASSWORD, ROOT, make_org
from tip_api.config import Settings
from tip_api.errors import ApiError
from tip_api.main import create_app
from tip_api.ratelimit import LoginLimiter


def test_limiter_window_and_reset():
    now = [0.0]
    lim = LoginLimiter(per_email=2, per_address=3, window_s=60, clock=lambda: now[0])
    lim.failed("a", "x@y"), lim.failed("a", "X@Y")
    with pytest.raises(ApiError) as e:
        lim.check("a", "x@y")
    assert e.value.status == 429 and int(e.value.headers["Retry-After"]) == 61
    lim.check("b", "x@y")                                     # another address is not blocked
    now[0] = 61
    lim.check("a", "x@y")                                     # the window has passed
    lim.failed("a", "p@q"), lim.failed("a", "r@s"), lim.failed("a", "t@u")
    with pytest.raises(ApiError):
        lim.check("a", "new@user")                            # too many failures from one address, any email
    lim.succeeded("a", "p@q")


def test_sign_in_is_limited_and_responses_carry_security_headers(dbs, owner):
    app = create_app(Settings(app_dsn=dbs["app"], storage_dir=dbs["storage"], contracts_dir=ROOT / "contracts", login_max_failures=2))
    org = make_org(owner, {"desk": ["bid_desk"]})
    c = TestClient(app)
    email = org["users"]["desk"]
    assert [c.post("/api/v1/auth/login", json={"email": email, "password": "wrong"}).status_code for _ in range(2)] == [401, 401]
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 429 and r.headers["Retry-After"] and r.json()["code"] == "E_RATE_LIMITED"   # even the right password waits
    h = c.get("/api/v1/health")
    assert h.headers["x-content-type-options"] == "nosniff" and h.headers["x-frame-options"] == "DENY"
    assert h.headers["content-security-policy"].startswith("default-src 'none'") and h.headers["cache-control"] == "no-store"
    assert "content-security-policy" not in c.get("/api/docs").headers


def test_a_database_deadlock_is_a_retryable_503_not_an_internal_error():
    # Deleting a tender while its job reports back can deadlock; the transaction rolled back, so the caller retries.
    from fastapi import FastAPI
    from sqlalchemy.exc import OperationalError
    from tip_api import errors
    import logging

    class Orig(Exception):
        sqlstate = "40P01"

    app = FastAPI()
    app.state.log = logging.getLogger("t")
    errors.install(app)

    @app.get("/boom")
    def boom():
        raise OperationalError("UPDATE job", {}, Orig("deadlock detected"))

    @app.get("/other")
    def other():
        raise RuntimeError("bug")

    c = TestClient(app, raise_server_exceptions=False)
    r = c.get("/boom")
    assert r.status_code == 503 and r.json()["retryable"] is True and r.headers["Retry-After"] == "2"
    assert c.get("/other").status_code == 500
