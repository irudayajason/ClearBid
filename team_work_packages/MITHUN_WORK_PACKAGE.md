# MITHUN WORK PACKAGE

Status: Proposed, pending Gate 6. Team: Team 1: Application Platform, Product Experience and Workflow.

**"If I identify myself as Jason, Mithun, Darshan or Nahyan, use only my assigned work package as the implementation ownership baseline. Do not take over another member's assigned scope or modify shared contracts without review and approval."**

## 1. Objective

Build the reliable backbone: domain model, database, API, identity, job orchestration, workflow, audit, exports and operations.

## 2. Module ownership

- apps/api: identity, tenders, documents, jobs, review, workflow, company, products, exports, audit
- PostgreSQL schema and migrations
- Mock worker
- CI, Compose, backup and restore
- Security checklist

## 3. Features to implement

| ID | Feature | Priority | Release | Acceptance criteria | Tests |
|---|---|---|---|---|---|
| FR-01 | Tender Package Intake | Must | R1 | A 4-file package including the 214-page RFP uploads; each file is stored with hash and type; a corrupt PDF is rejected without losing the others | TC-FR-01-P, TC-FR-01-N |
| FR-13 | Product Document Upload | Must | R1 | A datasheet is searchable by page after processing | TC-FR-13-P, TC-FR-13-N |
| FR-17 | Database Storage | Must | R1 | A forced failure mid-import leaves prior data unchanged | TC-FR-17-P, TC-FR-17-N |
| FR-19 | Multi-User Access | Must | R1 | Each role in the matrix passes allow and deny API tests | TC-FR-19-P, TC-FR-19-N |
| FR-20 | Task Assignment | Must | R1 | Assigning 5 items takes one action; the assignee sees them; the state machine in Doc 07 holds | TC-FR-20-P, TC-FR-20-N |
| FR-21 | Historical Data | Should | R1 | A closed tender stays searchable and read-only | TC-FR-21-P, TC-FR-21-N |
| FR-22 | Document Version Control | Must | R1 | After adding an addendum, the older version remains viewable and affected items are listed | TC-FR-22-P, TC-FR-22-N |
| FR-30 | Compliance Sheet Export | Must | R1 | Table A exports 90 rows in order; banned phrase raises a warning | TC-FR-30-P, TC-FR-30-N |
| FR-36 | Reminders and Escalation Alerts | Should | R2 | A task held 3 days alerts the single point of contact | TC-FR-36-P, TC-FR-36-N |
| FR-37 | OEM Confirmation Record | Should | R1 | A saved email is linked to selected items and retained immutably | TC-FR-37-P, TC-FR-37-N |
| FR-40 | Structured Export | Should | R1 | Export validates against the schemas | TC-FR-40-P, TC-FR-40-N |
| FR-42 | Audit History | Must | R1 | Every state change appears; update and delete on audit rows are denied | TC-FR-42-P, TC-FR-42-N |
| FR-43 | Verified Feedback Capture | Must | R1 | A correction yields a schema-valid feedback record | TC-FR-43-P, TC-FR-43-N |
| FR-49 | OEM External Access | Could | R3 | Deferred until approved | TC-FR-49-P, TC-FR-49-N |
| FR-50 | Job Orchestration and Monitoring | Must | R1 | A job survives worker loss and finishes on another worker | TC-FR-50-P, TC-FR-50-N |

**Quality attributes you own:**

| ID | Attribute | Target (proposed) |
|---|---|---|
| NFR-05 | Scalability | 20 concurrent users and 50 active tenders on the reference hub (provisional). |
| NFR-06 | Reliability | No acknowledged result lost across kill tests; job retry bounded at 3. |
| NFR-07 | Security | OWASP ASVS Level 1 checklist passed; no high findings open at release. |
| NFR-08 | Auditability | 100% of state changes have audit events with actor, time, before and after. |
| NFR-12 | Recoverability | Restore from backup verified; RPO 24 hours, RTO 4 hours for the hub (provisional). |
| NFR-14 | Data Isolation | Zero cross-organisation records in automated isolation tests. |
| NFR-15 | Licensing | All shipped components have a recorded licence; no AGPL or non-commercial dependency in the runtime path. |

## 4. Not owned

- Screens (Jason)
- Parsing and worker runtime (Darshan)
- AI logic (Nahyan)

## 5. Contracts and module boundaries

- **Inputs:** contracts/; job-result payloads from workers; uploaded files
- **Outputs:** API, migrations, worker endpoints, exports, deployment
- **Allowed paths:** `apps/api/`, `deploy/`, `.github/ or ci/`, `tools/mock_worker/`
- **Read-only unless reviewed:** `contracts/`, `ADRs/`, the numbered documents, other members' paths

## 6. Dependencies

Contract examples; Jason's screen needs

## 7. What you can build immediately

Mock worker replays golden results, so the whole platform works with no AI.

## 8. Must be coordinated

Any /worker change with Darshan and Nahyan; openapi changes with Jason

## 9. Phases

P0 repo, P2 scaffold, P3 jobs and review, P6 workflow, P7 feedback and pack registry, P8 hardening

## 10. Ordered tasks

| Task | Title | Week | Size | Requirements | Depends on |
|---|---|---|---|---|---|
| T-001 | Hardware inventory for all four | 1 | S | NFR-03 |  |
| T-003 | Repository, standards, branch rules | 1 | S | NFR-13 |  |
| T-004 | Contracts v1 reviewed; examples | 1-2 | M | NFR-13 |  |
| T-301 | API scaffold, CI, compose | 1-2 | M | FR-17 | T-003 |
| T-302 | Identity, roles, RLS | 2-3 | M | FR-19, NFR-14 | T-301 |
| T-303 | Tender and document services | 2-4 | M | FR-01, FR-22 | T-301 |
| T-304 | Audit service | 2-3 | M | FR-42 | T-301 |
| T-305 | Mock worker, fixture results | 2-3 | S | FR-50 | T-004 |
| T-306 | Job service and worker API | 3-4 | M | FR-50 | T-301 |
| T-307 | Review service and feedback | 4-5 | M | FR-16, FR-43 | T-304 |
| T-308 | Workflow state machines | 5-7 | M | FR-20 | T-302 |
| T-309 | Company and product services | 6-8 | M | FR-13 | T-303 |
| T-310 | OEM confirmation record | 9 | S | FR-37 | T-307 |
| T-311 | Retention and historical records | 10 | S | FR-21 | T-303 |
| T-312 | Backup, restore, upgrade tools | 10-12 | M | NFR-12 | T-301 |
| T-313 | Structured JSON export | 9 | S | FR-40 |  |
| T-314 | Compliance sheet export | 9-10 | M | FR-30 | T-209 |

## 11. Decisions already made

FastAPI, SQLAlchemy, Alembic, PostgreSQL 18, pgvector, lease-based jobs, state machines (ADRs). These are Proposed ADRs, so follow them unless a reviewed ADR changes them.

## 12. Decisions needing approval

Git host (O-14); retention (O-11); hub machine (O-06); role matrix

## 13. Acceptance criteria for this package

- Migrations upgrade from empty and from prior release
- Every state change has an audit event in the same transaction
- A duplicate job result is idempotent; a stale result gets 409
- Role and RLS tests pass
- Backup restores on a clean machine

## 14. Unit tests

- State machine transitions and guards
- Permission checks
- Lease expiry
- Hash chain
- Filename safety

## 15. Integration tests

- Upload to job to result with mock worker
- Concurrent review
- Crash during transaction
- Schemathesis against OpenAPI

## 16. Test fixtures

FX-07, FX-11 to FX-14; see `testing/FIXTURES.md`.

## 17. Performance criteria

20 users and 50 tenders meet NFR-05; list API p95 under 300 ms

## 18. Expected artifacts

API, migrations, compose files, runbooks, security checklist

## 19. Git and pull requests

Branch `mithun/<task-id>-<slug>` from `main`. Keep pull requests small. Include requirement IDs, test evidence and any RTM effect. One review is needed; shared interfaces need a reviewer from the other team.

## 20. Documentation

Admin guide, runbooks, data dictionary changes; update Document 08 evidence and any affected ADR.

## 21. Definition of Done

Use Document 10, section 3. A feature that only works on your laptop is not done.

## 22. Final demonstration

Install on a clean machine, sign in with different roles, run a mock analysis, kill the mock worker and recover, show audit trail, back up and restore.

## 23. For your AI coding agent

Read `agents/AGENT_PROJECT_CONTEXT.md`, then the other agent rules, then this file. Stop and ask a human before changing anything outside your allowed paths.
