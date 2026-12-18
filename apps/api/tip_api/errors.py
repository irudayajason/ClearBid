"""RFC 9457 problem documents with the stable codes of Document 06 section 8 (error.schema.json)."""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

RETRYABLE = {"E_INTERNAL", "E_PARSER_FAILED", "E_OCR_FAILED", "E_LLM_UNAVAILABLE", "E_OUT_OF_MEMORY"}


# Codes beyond Document 06: E_UNAUTHENTICATED, E_NOT_FOUND (CR-11), E_PRECONDITION_REQUIRED (428, D-002).


class ApiError(Exception):
    def __init__(self, status: int, code: str, title: str, detail: str | None = None, errors: list | None = None):
        self.status, self.code, self.title, self.detail, self.errors = status, code, title, detail, errors or []


def problem(request: Request, status: int, code: str, title: str, detail=None, errors=None) -> JSONResponse:
    body = {"type": f"https://tender-platform.local/errors/{code.lower().removeprefix('e_').replace('_', '-')}",
            "title": title, "status": status, "code": code, "detail": detail,
            "trace_id": getattr(request.state, "trace_id", None), "retryable": code in RETRYABLE, "errors": errors or []}
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


def _audit_denied(request: Request, e: ApiError):
    """FR-19, D-013: an unauthorised action returns 403 and is audited (own transaction, the action itself rolled back)."""
    from .audit import record
    route = request.scope.get("route")
    try:
        with request.app.state.db.org(request.state.org_id) as c:
            record(c, request.state.org_id, request.state.actor, "access.denied", "permission", e.detail or e.code,
                   after={"method": request.method, "route": getattr(route, "path", "?")}, trace_id=getattr(request.state, "trace_id", None))
    except Exception:          # never turn a 403 into a 500
        request.app.state.log.error("could not audit a refused action trace=%s", getattr(request.state, "trace_id", None))


def install(app):
    @app.exception_handler(ApiError)
    async def _api(request: Request, e: ApiError):
        if e.status == 403 and getattr(request.state, "org_id", None):
            _audit_denied(request, e)
        r = problem(request, e.status, e.code, e.title, e.detail, e.errors)
        for k, v in (getattr(e, "headers", None) or {}).items():       # e.g. Retry-After on 429 (D-015)
            r.headers[k] = v
        return r

    @app.exception_handler(RequestValidationError)
    async def _val(request: Request, e: RequestValidationError):
        errs = [{"loc": list(x.get("loc", [])), "msg": x.get("msg")} for x in e.errors()]
        return problem(request, 422, "E_VALIDATION", "Request is not valid", errors=errs)

    @app.exception_handler(Exception)
    async def _any(request: Request, e: Exception):
        # Two transactions crossing (a deadlock or a serialisation failure, e.g. deleting a tender while its job reports
        # back) is not a bug in the request: the transaction was rolled back, so the caller may simply send it again.
        if getattr(getattr(e, "orig", None), "sqlstate", None) in ("40P01", "40001"):
            request.app.state.log.warning("transaction conflict %s trace=%s", type(e).__name__, getattr(request.state, "trace_id", None))
            r = problem(request, 503, "E_INTERNAL", "The database was busy. Try again.")
            r.headers["Retry-After"] = "2"
            return r
        # Details stay in the server log by type only; document content never reaches logs or clients.
        request.app.state.log.error("unhandled %s trace=%s", type(e).__name__, getattr(request.state, "trace_id", None))
        return problem(request, 500, "E_INTERNAL", "Internal error")
