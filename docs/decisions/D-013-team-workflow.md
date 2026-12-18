# D-013 Team workflow: tasks, user administration and retention (P6b)

| Field | Value |
|---|---|
| Date | 30 Nov 2026 |
| Status | Accepted (built and tested) |
| Contract | 1.12.0 (minor): `GET`/`POST /users`, `POST /users/{id}`, `POST /users/{id}/password`, `GET`/`POST /tasks` (implemented, one task per item), `POST /tasks/{id}/transitions` (implemented), `POST /tasks/{id}/assign`, `GET /tasks/{id}/history`, `POST /tenders/{id}/retention-requests`, `GET /retention-requests`, `POST /retention-requests/{id}/decide`; `q` on `GET /tenders`; task and checklist counts on `GET /dashboard`; new error code `E_GONE` (410) |
| Requirements | FR-18 (tracker counts), FR-19, FR-20, FR-21; Document 07 sections 2 and 6 |

## Problem

One person ran each tender, and everything else was "ask around". Accounts could only be made with the admin CLI. A closed tender could still be edited, and nothing removed old tender files.

## Decision

1. **Tasks (FR-20).**
   - `POST /tasks` creates one task per chosen item for one active person with one due date: assigning five items is one action.
   - Items are requirements, checklist items, compliance results or documents of the tender.
   - Inactive assignees and items of another tender are refused.
   - The state machine is Document 07 section 6:
     - the assignee starts, submits and reworks;
     - a reviewer (anyone with `task.assign`, or the task's creator) approves, sends back, reopens or cancels, with a reason for the last three.
   - Every move and reassignment is kept in `task_event` (append-only) and audited.
   - Overdue tasks are marked. "My tasks" lists one's own work and what waits for review.
   - The portfolio shows open and overdue tasks and checklist progress per tender (FR-18).
   - One item per task replaces Document 06's `task_item` table. A task is then one thing to do, which is what the tracker counts.
2. **User administration (FR-19).**
   - Administrators create accounts (password 12 characters or more), change roles, deactivate and set passwords.
   - Changing roles, setting a password or deactivating ends the person's sessions, so new rights apply at once.
   - An administrator cannot remove their own admin role or deactivate themselves.
   - Colleagues see names and roles to assign work, never email addresses.
3. **Every refused action is audited.** A 403 writes `access.denied` with the permission, method and route, in its own transaction, so the refused action changes nothing.
4. **The role matrix is tested end to end.** Every permission is called by one user of every role. Allowed roles must not get 403; every other role must.
5. **Closed tenders (won, lost, withdrawn, cancelled, no-go) are read-only, and retention needs two people (FR-21).**
   - Uploads, jobs, reviews, checklist, conflict, amendment, compliance and task changes answer 409.
   - Closed and archived tenders stay searchable (`GET /tenders?q=`).
   - A Manager asks to delete a closed tender's files, and an administrator who is not the requester approves. Approval deletes the original files (unless another tender shares the same file) and the parses. The tender record, requirements, reviews, decisions, outcome and audit trail are kept for reporting. The content endpoint then answers 410 (`E_GONE`).

## Consequences and limits

- No outbound notifications in R1 (Document 07 section 10): assignees see their work on "My tasks".
- Tasks for items in a closed tender cannot be created. Existing tasks keep their state.
- Deleting files cannot be undone; the request and decision are audited.
