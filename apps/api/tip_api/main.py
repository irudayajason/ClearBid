"""Hub API application (T-301). Provisional: built against contracts v1.0.0, which are not yet frozen (M0)."""
import re
import logging
import time
import uuid

from fastapi import FastAPI, Request

from . import errors
from .config import Settings, load
from .contracts import Contracts
from .db import Database
from .ratelimit import LoginLimiter
from .routers import ai, auth, fastlane, changes, company, compliance, core, desk, improve, review, team, worker, workflow
from .secretbox import SecretBox
from .storage import FileStore


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load()
    if settings.sms_provider == "fixed" and not re.fullmatch(r"\d{4,8}", settings.otp_fixed_code or ""):
        raise RuntimeError("TIP_SMS_PROVIDER=fixed needs TIP_OTP_FIXED_CODE of 4 to 8 digits")
    if settings.otp_channel not in ("sms", "email"):
        raise RuntimeError("TIP_OTP_CHANNEL must be sms or email")
    if settings.otp_channel == "email":
        if settings.email_provider not in ("console", "smtp", "fixed"):
            raise RuntimeError("TIP_EMAIL_PROVIDER must be console, smtp or fixed")
        if settings.email_provider == "fixed" and not re.fullmatch(r"\d{4,8}", settings.otp_fixed_code or ""):
            raise RuntimeError("TIP_EMAIL_PROVIDER=fixed needs TIP_OTP_FIXED_CODE of 4 to 8 digits")
        if settings.email_provider == "smtp" and not (settings.smtp_host and settings.smtp_from):
            raise RuntimeError("TIP_EMAIL_PROVIDER=smtp needs TIP_SMTP_HOST and TIP_SMTP_FROM (or TIP_SMTP_USER)")
    app = FastAPI(title="ClearBid API", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.settings = settings
    app.state.db = Database(settings.app_dsn)
    app.state.files = FileStore(settings.storage_dir)
    app.state.contracts = Contracts(settings.contracts_dir)
    app.state.secrets = SecretBox(settings.secret_key, settings.storage_dir)
    app.state.log = logging.getLogger("tip.api")
    app.state.login_limiter = LoginLimiter(settings.login_max_failures, settings.login_max_failures * 6, settings.login_window_s)
    errors.install(app)

    @app.middleware("http")
    async def trace(request: Request, call_next):
        request.state.trace_id = request.headers.get("x-trace-id") or uuid.uuid4().hex[:16]
        t0 = time.perf_counter()
        response = await call_next(request)
        route = request.scope.get("route")
        # Route template only: ids, filenames and bodies are never logged.
        app.state.log.info("%s %s %s %.0fms trace=%s", request.method, getattr(route, "path", "?"), response.status_code,
                           (time.perf_counter() - t0) * 1000, request.state.trace_id)
        response.headers["X-Trace-Id"] = request.state.trace_id
        # D-015: security headers. Document content keeps the browser PDF viewer working; everything else is locked down.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if not request.url.path.endswith("/content") and not request.url.path.startswith(("/api/docs", "/api/openapi")):
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            if request.url.path.startswith("/api/v1/") and "Cache-Control" not in response.headers:
                response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/v1/health")
    def health():
        with app.state.db.anon() as c:
            c.exec_driver_sql("SELECT 1")
        return {"status": "ok"}

    app.include_router(core.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(ai.router, prefix="/api/v1")
    app.include_router(fastlane.router, prefix="/api/v1")
    app.include_router(worker.router, prefix="/api/v1")
    app.include_router(review.router, prefix="/api/v1")
    app.include_router(changes.router, prefix="/api/v1")
    app.include_router(workflow.router, prefix="/api/v1")
    app.include_router(company.router, prefix="/api/v1")
    app.include_router(compliance.router, prefix="/api/v1")
    app.include_router(team.router, prefix="/api/v1")
    app.include_router(improve.router, prefix="/api/v1")
    app.include_router(desk.router, prefix="/api/v1")
    return app
