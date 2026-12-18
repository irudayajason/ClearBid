"""Team workflow (P6b, decision D-013, contract 1.12.0): user administration (FR-19), tasks (FR-20, Document 07
section 6) and retention of closed tenders (FR-21).

GET  /users                         people in the organisation (administrators also see inactive accounts)
POST /users                         create an account with roles and an initial password (user.manage)
POST /users/{id}                    change name, roles or active (user.manage); deactivation ends the person's sessions
POST /users/{id}/password           set a new password (user.manage); ends the person's sessions
GET  /tasks                         tasks, filtered by tender, assignee (me), state, overdue
POST /tasks                         assign one task per item to one person in one action (task.assign)
POST /tasks/{id}/transitions        move a task (Document 07 section 6); the assignee works, a reviewer approves
POST /tasks/{id}/assign             reassign; the history keeps who had it
POST /tenders/{id}/retention-requests   a Manager asks to delete a closed tender's files
GET  /retention-requests             pending and decided requests (user.manage)
POST /retention-requests/{id}/decide an administrator approves (files and parses deleted, records kept) or rejects
"""
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from .. import serialize as S
from ..audit import record
from ..db import one, rows
from ..errors import ApiError
from ..security import Principal, current_user, hash_password, permission
from .core import CLOSED, _tender, assert_open

router = APIRouter()
ROLES = {"bid_desk", "sales", "presales", "finance", "commercial", "manager", "admin", "ai_steward", "viewer"}
MIN_PASSWORD = 12


def _uuid(v, what):
    try:
        uuid.UUID(str(v))
    except ValueError:
        raise ApiError(404, "E_NOT_FOUND", f"{what} not found")


# ---------------------------------------------------------------- users (FR-19)

def _users(c, include_inactive: bool, email_codes: bool = False) -> list[dict]:
    # D-019: "two-step on" means a verified address when codes go by email, a verified mobile when they go by SMS.
    us = rows(c, """SELECT id, email, display_name, department, is_active, created_at,
                           CASE WHEN :em THEN email_verified_at ELSE phone_verified_at END AS verified_at
                    FROM app_user WHERE (:all OR is_active) ORDER BY lower(display_name)""",
              all=include_inactive, em=email_codes)
    roles = {}
    for r in rows(c, "SELECT user_id, role_code FROM user_role"):
        roles.setdefault(str(r["user_id"]), []).append(r["role_code"])
    return [{"user_id": str(u["id"]), "email": u["email"], "display_name": u["display_name"], "department": u["department"],
             "is_active": u["is_active"], "roles": sorted(roles.get(str(u["id"]), [])), "created_at": S._iso(u["created_at"]),
             "two_step": u["verified_at"] is not None} for u in us]


def _email_codes(request: Request) -> bool:
    return request.app.state.settings.otp_channel == "email"


@router.get("/users")
def list_users(request: Request, p: Principal = Depends(current_user)):
    admin = "user.manage" in p.permissions
    if not admin:
        p.require("tender.view")
    with request.app.state.db.org(p.org_id) as c:
        us = _users(c, admin, _email_codes(request))
    if not admin:              # colleagues see names and roles to assign work, not email addresses
        us = [{"user_id": u["user_id"], "display_name": u["display_name"], "roles": u["roles"], "is_active": True} for u in us]
    return us


class UserIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    display_name: str = Field(min_length=1, max_length=200)
    roles: list[str] = Field(min_length=1, max_length=9)
    password: str = Field(min_length=MIN_PASSWORD, max_length=200)
    department: str | None = Field(default=None, max_length=200)


def _roles_ok(roles):
    bad = set(roles) - ROLES
    if bad:
        raise ApiError(422, "E_VALIDATION", f"Unknown role(s): {', '.join(sorted(bad))}")


@router.post("/users", status_code=201)
def create_user(body: UserIn, request: Request, p: Principal = Depends(permission("user.manage"))):
    _roles_ok(body.roles)
    with request.app.state.db.org(p.org_id) as c:
        if one(c, "SELECT 1 FROM auth_user_by_email(:e)", e=body.email):
            raise ApiError(409, "E_CONFLICT_STATE", "An account with this email already exists")
        u = one(c, """INSERT INTO app_user (organization_id, email, display_name, password_hash, department) VALUES (:o, :e, :n, :h, :d)
                      RETURNING id""", o=p.org_id, e=body.email.strip(), n=body.display_name.strip(), h=hash_password(body.password), d=body.department)
        for r in sorted(set(body.roles)):
            c.execute(text("INSERT INTO user_role VALUES (:u, :r)"), {"u": u["id"], "r": r})
        record(c, p.org_id, ("user", p.user_id), "user.create", "app_user", u["id"],
               after={"display_name": body.display_name, "roles": sorted(set(body.roles))}, trace_id=request.state.trace_id)
        return next(x for x in _users(c, True, _email_codes(request)) if x["user_id"] == str(u["id"]))


class UserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    roles: list[str] | None = Field(default=None, min_length=1, max_length=9)
    is_active: bool | None = None
    department: str | None = Field(default=None, max_length=200)


@router.post("/users/{user_id}")
def update_user(user_id: str, body: UserPatch, request: Request, p: Principal = Depends(permission("user.manage"))):
    _uuid(user_id, "User")
    if body.roles is not None:
        _roles_ok(body.roles)
    if user_id == p.user_id and (body.is_active is False or (body.roles is not None and "admin" not in body.roles)):
        raise ApiError(409, "E_CONFLICT_STATE", "You cannot remove your own administrator access; ask another administrator")
    with request.app.state.db.org(p.org_id) as c:
        before = next((x for x in _users(c, True, _email_codes(request)) if x["user_id"] == user_id), None)
        if not before:
            raise ApiError(404, "E_NOT_FOUND", "User not found")
        if body.roles is not None:
            c.execute(text("DELETE FROM user_role WHERE user_id = :u"), {"u": user_id})
            for r in sorted(set(body.roles)):
                c.execute(text("INSERT INTO user_role VALUES (:u, :r)"), {"u": user_id, "r": r})
        c.execute(text("""UPDATE app_user SET display_name = coalesce(:n, display_name), is_active = coalesce(:a, is_active),
                          department = CASE WHEN :dset THEN :d ELSE department END WHERE id = :u"""),
                  {"n": body.display_name, "a": body.is_active, "dset": "department" in body.model_fields_set, "d": body.department, "u": user_id})
        if body.is_active is False or (body.roles is not None and set(body.roles) != set(before["roles"])):
            c.execute(text("DELETE FROM user_session WHERE user_id = :u"), {"u": user_id})     # new rights apply at next sign-in
        after = next(x for x in _users(c, True, _email_codes(request)) if x["user_id"] == user_id)
        keys = ("display_name", "roles", "is_active", "department")
        record(c, p.org_id, ("user", p.user_id), "user.update", "app_user", user_id,
               before={k: before[k] for k in keys}, after={k: after[k] for k in keys}, trace_id=request.state.trace_id)
    return after


class PasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=MIN_PASSWORD, max_length=200)


@router.post("/users/{user_id}/password", status_code=204)
def set_password(user_id: str, body: PasswordIn, request: Request, p: Principal = Depends(permission("user.manage"))):
    _uuid(user_id, "User")
    with request.app.state.db.org(p.org_id) as c:
        if not one(c, "SELECT 1 FROM app_user WHERE id = :u", u=user_id):
            raise ApiError(404, "E_NOT_FOUND", "User not found")
        c.execute(text("UPDATE app_user SET password_hash = :h WHERE id = :u"), {"h": hash_password(body.password), "u": user_id})
        c.execute(text("DELETE FROM user_session WHERE user_id = :u"), {"u": user_id})
        record(c, p.org_id, ("user", p.user_id), "user.password_reset", "app_user", user_id, trace_id=request.state.trace_id)


# ---------------------------------------------------------------- tasks (FR-20)

ITEM_SQL = {"requirement": "SELECT tender_id, left(text, 300) AS label FROM requirement WHERE id = :i",
            "checklist_item": "SELECT tender_id, name AS label FROM checklist_item WHERE id = :i",
            "compliance_result": """SELECT r.tender_id, left(q.text, 300) AS label FROM compliance_result r JOIN requirement q ON q.id = r.requirement_id
                                    WHERE r.id = :i""",
            "document": "SELECT d.tender_id, v.filename AS label FROM document_version v JOIN document d ON d.id = v.document_id WHERE v.id = :i"}
# (from, to): who may make it - "assignee" or "reviewer" (task.assign or the task's creator)
TASK_MOVES = {("open", "in_progress"): "assignee", ("in_progress", "submitted"): "assignee", ("open", "submitted"): "assignee",
              ("submitted", "approved"): "reviewer", ("submitted", "rejected"): "reviewer", ("rejected", "in_progress"): "assignee",
              ("approved", "reopened"): "reviewer", ("reopened", "in_progress"): "assignee", ("open", "cancelled"): "reviewer",
              ("in_progress", "cancelled"): "reviewer"}
NEEDS_COMMENT = {"rejected", "reopened", "cancelled"}


def task_out(t: dict) -> dict:
    now = datetime.now(timezone.utc)
    return {"task_id": str(t["id"]), "tender_id": str(t["tender_id"]), "tender_title": t.get("tender_title"), "title": t["title"],
            "item_type": t["item_type"], "item_id": str(t["item_id"]) if t["item_id"] else None,
            "assignee_id": str(t["assignee_id"]), "assignee_name": t.get("assignee_name"), "created_by_name": t.get("creator_name"),
            "due_at": S._iso(t["due_at"]), "state": t["state"], "note": t["note"], "row_version": t["row_version"],
            "overdue": bool(t["due_at"] and t["due_at"] < now and t["state"] not in ("approved", "cancelled")),
            "updated_at": S._iso(t["updated_at"])}


TASK_SQL = """SELECT k.*, a.display_name AS assignee_name, b.display_name AS creator_name, t.title AS tender_title
              FROM task k JOIN app_user a ON a.id = k.assignee_id JOIN app_user b ON b.id = k.created_by JOIN tender t ON t.id = k.tender_id"""


@router.get("/tasks")
def list_tasks(request: Request, tender_id: str | None = None, assignee: str | None = None, state: str | None = None, overdue: bool = False,
               p: Principal = Depends(permission("tender.view"))):
    who = p.user_id if assignee == "me" else assignee
    if who:
        _uuid(who, "User")
    if tender_id:
        _uuid(tender_id, "Tender")
    with request.app.state.db.org(p.org_id) as c:
        ts = rows(c, TASK_SQL + """ WHERE (CAST(:t AS uuid) IS NULL OR k.tender_id = CAST(:t AS uuid))
                                    AND (CAST(:a AS uuid) IS NULL OR k.assignee_id = CAST(:a AS uuid))
                                    AND (CAST(:s AS text) IS NULL OR k.state = :s)
                                    AND (NOT :od OR (k.due_at < now() AND k.state NOT IN ('approved', 'cancelled')))
                                    ORDER BY k.due_at NULLS LAST, k.created_at""", t=tender_id, a=who, s=state, od=overdue)
    return [task_out(t) for t in ts]


class TaskItem(BaseModel):
    type: Literal["requirement", "checklist_item", "compliance_result", "document"]
    id: str


class TasksIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tender_id: str
    assignee_id: str
    due_at: datetime | None = None
    items: list[TaskItem] = Field(default_factory=list, max_length=500)
    title: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=2000)


@router.post("/tasks", status_code=201)
def create_tasks(body: TasksIn, request: Request, p: Principal = Depends(permission("task.assign"))):
    """One task per item, all for one person with one due date: assigning five items is one action (FR-20)."""
    _uuid(body.tender_id, "Tender")
    _uuid(body.assignee_id, "User")
    if not body.items and not (body.title or "").strip():
        raise ApiError(422, "E_VALIDATION", "Choose items to assign, or give the task a title")
    with request.app.state.db.org(p.org_id) as c:
        t = _tender(c, body.tender_id)
        assert_open(t)
        a = one(c, "SELECT display_name, is_active FROM app_user WHERE id = :u", u=body.assignee_id)
        if not a:
            raise ApiError(404, "E_NOT_FOUND", "User not found")
        if not a["is_active"]:
            raise ApiError(422, "E_VALIDATION", "This person's account is inactive; choose someone else")
        made = []
        specs = [(it.type, it.id) for it in body.items] or [("none", None)]
        for kind, iid in specs:
            label = (body.title or "").strip()
            if kind != "none":
                _uuid(iid, "Item")
                found = one(c, ITEM_SQL[kind], i=iid)
                if not found or str(found["tender_id"]) != body.tender_id:
                    raise ApiError(422, "E_VALIDATION", f"The {kind.replace('_', ' ')} {iid} is not part of this tender")
                label = label or found["label"]
            k = one(c, """INSERT INTO task (organization_id, tender_id, title, item_type, item_id, assignee_id, created_by, due_at, note)
                          VALUES (:o, :t, :ti, :it, :ii, :a, :u, :d, :n) RETURNING id""",
                    o=p.org_id, t=body.tender_id, ti=label[:500], it=kind, ii=iid, a=body.assignee_id, u=p.user_id, d=body.due_at, n=body.note)
            c.execute(text("INSERT INTO task_event (organization_id, task_id, from_state, to_state, actor_id) VALUES (:o, :k, NULL, 'open', :u)"),
                      {"o": p.org_id, "k": k["id"], "u": p.user_id})
            made.append(str(k["id"]))
        record(c, p.org_id, ("user", p.user_id), "task.assign", "tender", body.tender_id,
               after={"tasks": len(made), "assignee_id": body.assignee_id, "due_at": S._iso(body.due_at)}, trace_id=request.state.trace_id)
        out = [task_out(x) for x in rows(c, TASK_SQL + " WHERE k.id = ANY(CAST(:ids AS uuid[])) ORDER BY k.created_at", ids=made)]
    return out


class TaskMove(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to_state: str
    comment: str | None = Field(default=None, max_length=2000)
    row_version: int | None = None


def _task(c, task_id: str) -> dict:
    _uuid(task_id, "Task")
    t = one(c, "SELECT * FROM task WHERE id = :i FOR UPDATE", i=task_id)
    if not t:
        raise ApiError(404, "E_NOT_FOUND", "Task not found")
    return t


@router.post("/tasks/{task_id}/transitions")
def move_task(task_id: str, body: TaskMove, request: Request, p: Principal = Depends(permission("tender.view"))):
    with request.app.state.db.org(p.org_id) as c:
        t = _task(c, task_id)
        if body.row_version is not None and body.row_version != t["row_version"]:
            raise ApiError(409, "E_STALE_VERSION", "The task changed since you opened it; reload and try again")
        who = TASK_MOVES.get((t["state"], body.to_state))
        if not who:
            raise ApiError(409, "E_CONFLICT_STATE", f"A task that is {t['state']} cannot become {body.to_state}")
        is_reviewer = "task.assign" in p.permissions or str(t["created_by"]) == p.user_id
        if who == "assignee" and str(t["assignee_id"]) != p.user_id:
            raise ApiError(403, "E_FORBIDDEN", "Only the person the task is assigned to can do this", "task.assignee")
        if who == "reviewer" and not is_reviewer:
            raise ApiError(403, "E_FORBIDDEN", "Only a reviewer (who assigns tasks) can do this", "task.assign")
        comment = (body.comment or "").strip() or None
        if body.to_state in NEEDS_COMMENT and not comment:
            raise ApiError(422, "E_VALIDATION", "Say why", errors=[{"loc": ["comment"], "msg": "required"}])
        n = one(c, "UPDATE task SET state = :s, row_version = row_version + 1, updated_at = now() WHERE id = :i RETURNING *", s=body.to_state, i=task_id)
        c.execute(text("INSERT INTO task_event (organization_id, task_id, from_state, to_state, actor_id, comment) VALUES (:o, :k, :f, :t, :u, :c)"),
                  {"o": p.org_id, "k": task_id, "f": t["state"], "t": body.to_state, "u": p.user_id, "c": comment})
        record(c, p.org_id, ("user", p.user_id), "task.transition", "task", task_id, before={"state": t["state"]},
               after={"state": body.to_state}, trace_id=request.state.trace_id)
        return task_out(one(c, TASK_SQL + " WHERE k.id = :i", i=n["id"]))


class AssignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assignee_id: str
    due_at: datetime | None = None


@router.post("/tasks/{task_id}/assign")
def reassign(task_id: str, body: AssignIn, request: Request, p: Principal = Depends(permission("task.assign"))):
    _uuid(body.assignee_id, "User")
    with request.app.state.db.org(p.org_id) as c:
        t = _task(c, task_id)
        if t["state"] in ("approved", "cancelled"):
            raise ApiError(409, "E_CONFLICT_STATE", "A finished task cannot be reassigned")
        a = one(c, "SELECT display_name, is_active FROM app_user WHERE id = :u", u=body.assignee_id)
        if not a or not a["is_active"]:
            raise ApiError(422, "E_VALIDATION", "Choose an active person")
        c.execute(text("""UPDATE task SET assignee_id = :a, due_at = coalesce(:d, due_at), row_version = row_version + 1, updated_at = now()
                          WHERE id = :i"""), {"a": body.assignee_id, "d": body.due_at, "i": task_id})
        old = one(c, "SELECT display_name FROM app_user WHERE id = :u", u=t["assignee_id"])["display_name"]
        c.execute(text("INSERT INTO task_event (organization_id, task_id, from_state, to_state, actor_id, comment) VALUES (:o, :k, :s, :s, :u, :c)"),
                  {"o": p.org_id, "k": task_id, "s": t["state"], "u": p.user_id, "c": f"Reassigned from {old} to {a['display_name']}"})
        record(c, p.org_id, ("user", p.user_id), "task.reassign", "task", task_id, before={"assignee_id": str(t["assignee_id"])},
               after={"assignee_id": body.assignee_id}, trace_id=request.state.trace_id)
        return task_out(one(c, TASK_SQL + " WHERE k.id = :i", i=task_id))


@router.get("/tasks/{task_id}/history")
def task_history(task_id: str, request: Request, p: Principal = Depends(permission("tender.view"))):
    _uuid(task_id, "Task")
    with request.app.state.db.org(p.org_id) as c:
        return [{"from_state": e["from_state"], "to_state": e["to_state"], "actor": e["name"], "comment": e["comment"], "at": S._iso(e["at"])}
                for e in rows(c, """SELECT e.*, u.display_name AS name FROM task_event e JOIN app_user u ON u.id = e.actor_id
                                    WHERE e.task_id = :k ORDER BY e.id""", k=task_id)]


# ---------------------------------------------------------------- retention (FR-21)

class RetentionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=1, max_length=2000)


def _req_out(r: dict) -> dict:
    return {"request_id": str(r["id"]), "tender_id": str(r["tender_id"]), "tender_title": r.get("title"), "reason": r["reason"], "state": r["state"],
            "requested_by": r.get("requester"), "requested_at": S._iso(r["requested_at"]), "decided_at": S._iso(r["decided_at"]),
            "decision_note": r["decision_note"]}


@router.post("/tenders/{tender_id}/retention-requests", status_code=201)
def request_purge(tender_id: str, body: RetentionIn, request: Request, p: Principal = Depends(permission("decision.record"))):
    with request.app.state.db.org(p.org_id) as c:
        t = _tender(c, tender_id)
        if t["state"] not in CLOSED:
            raise ApiError(409, "E_CONFLICT_STATE", "Only a closed tender (won, lost, withdrawn, cancelled or no-go) can be deleted")
        if t["purged_at"]:
            raise ApiError(409, "E_CONFLICT_STATE", "This tender's files were already deleted")
        if one(c, "SELECT 1 FROM retention_request WHERE tender_id = :t AND state = 'pending'", t=tender_id):
            raise ApiError(409, "E_CONFLICT_STATE", "A request is already waiting for an administrator")
        r = one(c, "INSERT INTO retention_request (organization_id, tender_id, reason, requested_by) VALUES (:o, :t, :r, :u) RETURNING *",
                o=p.org_id, t=tender_id, r=body.reason.strip(), u=p.user_id)
        record(c, p.org_id, ("user", p.user_id), "retention.request", "tender", tender_id, after={"request_id": str(r["id"])},
               trace_id=request.state.trace_id)
    return _req_out(r)


@router.get("/retention-requests")
def list_purge_requests(request: Request, p: Principal = Depends(permission("user.manage"))):
    with request.app.state.db.org(p.org_id) as c:
        return [_req_out(r) for r in rows(c, """SELECT r.*, t.title, u.display_name AS requester FROM retention_request r JOIN tender t ON t.id = r.tender_id
                                                JOIN app_user u ON u.id = r.requested_by ORDER BY r.requested_at DESC""")]


class DecideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approve: bool
    note: str | None = Field(default=None, max_length=2000)


@router.post("/retention-requests/{request_id}/decide")
def decide_purge(request_id: str, body: DecideIn, request: Request, p: Principal = Depends(permission("user.manage"))):
    """FR-21: on approval the tender's original files and parses are deleted; the tender record, requirements, reviews,
    decisions, outcome and audit trail are kept for reporting. A file shared with another tender is kept."""
    _uuid(request_id, "Request")
    st = request.app.state
    with st.db.org(p.org_id) as c:
        r = one(c, "SELECT * FROM retention_request WHERE id = :i FOR UPDATE", i=request_id)
        if not r:
            raise ApiError(404, "E_NOT_FOUND", "Request not found")
        if r["state"] != "pending":
            raise ApiError(409, "E_CONFLICT_STATE", "This request was already decided")
        if str(r["requested_by"]) == p.user_id:
            raise ApiError(409, "E_CONFLICT_STATE", "Someone other than the requester must decide")
        removed = 0
        if body.approve:
            vs = rows(c, """SELECT v.id, v.storage_key FROM document_version v JOIN document d ON d.id = v.document_id WHERE d.tender_id = :t""",
                      t=r["tender_id"])
            ids = [str(v["id"]) for v in vs]
            c.execute(text("DELETE FROM canonical_document WHERE document_version_id = ANY(CAST(:ids AS uuid[]))"), {"ids": ids})
            for v in vs:
                shared = one(c, """SELECT count(*) AS n FROM document_version v JOIN document d ON d.id = v.document_id
                                   WHERE v.storage_key = :k AND (d.tender_id IS NULL OR d.tender_id <> :t)""", k=v["storage_key"], t=r["tender_id"])["n"]
                if not shared and st.files.delete(v["storage_key"]):
                    removed += 1
            c.execute(text("UPDATE tender SET purged_at = now(), row_version = row_version + 1 WHERE id = :t"), {"t": r["tender_id"]})
        c.execute(text("""UPDATE retention_request SET state = :s, decided_by = :u, decided_at = now(), decision_note = :n WHERE id = :i"""),
                  {"s": "approved" if body.approve else "rejected", "u": p.user_id, "n": (body.note or "").strip() or None, "i": request_id})
        record(c, p.org_id, ("user", p.user_id), "retention.decide", "tender", r["tender_id"],
               after={"request_id": request_id, "approved": body.approve, "files_deleted": removed}, trace_id=request.state.trace_id)
        out = one(c, """SELECT r.*, t.title, u.display_name AS requester FROM retention_request r JOIN tender t ON t.id = r.tender_id
                        JOIN app_user u ON u.id = r.requested_by WHERE r.id = :i""", i=request_id)
    return {**_req_out(out), "files_deleted": removed}
