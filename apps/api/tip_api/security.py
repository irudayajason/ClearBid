"""Identity: passwords, sessions, worker tokens and server-side permission checks (T-302, Document 07 section 2).

The role-to-permission matrix is the Document 07 proposal; "own items" rules arrive with the review service (T-307).
"""
import hashlib
import secrets
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Request

from .db import one, rows
from .errors import ApiError

ph = PasswordHasher()
SESSION_COOKIE = "tip_session"

PERMISSIONS = {
    "tender.view": {"bid_desk", "sales", "presales", "finance", "commercial", "manager", "admin", "ai_steward", "viewer"},
    "tender.create": {"bid_desk", "sales", "presales", "manager"},
    "document.upload": {"bid_desk", "sales", "presales", "manager"},
    "analysis.start": {"bid_desk", "sales", "presales", "manager"},
    "requirement.review": {"bid_desk", "presales", "manager"},
    "conflict.resolve": {"bid_desk", "presales", "manager"},
    "checklist.update": {"bid_desk", "presales", "manager"},          # D-007, FR-32
    "compliance.review": {"presales", "manager"},
    "task.assign": {"bid_desk", "sales", "manager"},
    "tender.advance": {"bid_desk", "manager"},                         # D-011: lifecycle moves (Document 07 section 4)
    "company.manage": {"bid_desk", "presales", "finance", "manager"},  # D-011: company evidence records (FR-26)
    "decision.record": {"manager"},
    "bid.approve": {"manager"},
    "price.view": {"bid_desk", "sales", "finance", "commercial", "manager"},
    "export.create": {"bid_desk", "sales", "presales", "manager"},     # D-012: compliance sheet and JSON exports (FR-30, FR-40)
    "user.manage": {"admin"},
    "pack.activate": {"ai_steward"},
    "triage.manage": {"ai_steward", "manager"},                       # D-014: feedback triage and the regression set
    "audit.view": {"manager", "admin"},
    "ai.configure": {"admin", "ai_steward"},                          # D-016: AI provider, model and API key
    "tender.delete": {"manager", "admin"},                            # D-018: delete a tender and everything made from it
}


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_password(pw: str) -> str:
    return ph.hash(pw)


def verify_password(h: str, pw: str) -> bool:
    try:
        return ph.verify(h, pw)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


@dataclass
class Principal:
    user_id: str
    org_id: str
    display_name: str
    roles: list[str]
    mfa_passed: bool = True              # D-017: false until the mobile code is set up, when the deployment requires it

    @property
    def permissions(self) -> list[str]:
        return sorted(p for p, allowed in PERMISSIONS.items() if allowed & set(self.roles))

    def require(self, perm: str):
        if perm not in self.permissions:
            raise ApiError(403, "E_FORBIDDEN", "You do not have permission for this action", perm)


def current_user_any(request: Request) -> Principal:
    """The signed-in person, even if the second step is still to be set up (used by /users/me and the account steps)."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise ApiError(401, "E_UNAUTHENTICATED", "Sign in required")
    db = request.app.state.db
    with db.anon() as c:
        s = one(c, "SELECT * FROM auth_session(:h)", h=token_hash(token))
    if not s:
        raise ApiError(401, "E_UNAUTHENTICATED", "Session expired or invalid")
    with db.org(s["organization_id"]) as c:
        u = one(c, "SELECT display_name FROM app_user WHERE id = :u", u=s["user_id"])
        roles = [r["role_code"] for r in rows(c, "SELECT role_code FROM user_role WHERE user_id = :u", u=s["user_id"])]
    request.state.actor = ("user", str(s["user_id"]))
    request.state.org_id = str(s["organization_id"])           # D-013: lets a refused action be audited
    return Principal(str(s["user_id"]), str(s["organization_id"]), u["display_name"], roles, bool(s["mfa_passed"]))


def current_user(request: Request) -> Principal:
    p = current_user_any(request)
    if not p.mfa_passed and request.app.state.settings.mfa_required:
        raise ApiError(403, "E_MFA_REQUIRED", "Set up two-step verification with your mobile number first")
    return p


def permission(perm: str):
    def dep(p: Principal = Depends(current_user)) -> Principal:
        p.require(perm)
        return p
    return dep


@dataclass
class WorkerPrincipal:
    worker_id: str
    name: str
    org_id: str
    capabilities: list[str]


def current_worker(request: Request) -> WorkerPrincipal:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise ApiError(401, "E_UNAUTHENTICATED", "Worker token required")
    with request.app.state.db.anon() as c:
        w = one(c, "SELECT * FROM auth_worker(:h)", h=token_hash(auth[7:].strip()))
    if not w:
        raise ApiError(401, "E_UNAUTHENTICATED", "Unknown worker token")
    request.state.actor = ("worker", w["name"])
    return WorkerPrincipal(str(w["id"]), w["name"], str(w["organization_id"]), list(w["capabilities"] or []))
