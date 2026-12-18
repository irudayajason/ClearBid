# JASON WORK PACKAGE

Status: Proposed, pending Gate 6. Team: Team 1: Application Platform, Product Experience and Workflow.

**"If I identify myself as Jason, Mithun, Darshan or Nahyan, use only my assigned work package as the implementation ownership baseline. Do not take over another member's assigned scope or modify shared contracts without review and approval."**

## 1. Objective

Build the product people actually use: the tender workspace, the evidence-linked review experience, tracker and go/no-go brief, and prove them with end-to-end and usability tests.

## 2. Module ownership

- apps/web: all screens
- Evidence viewer with PDF.js highlights
- Requirement, conflict and compliance review experiences
- Tracker, deadlines and annexure progress
- Go/no-go brief
- Company evidence library UI
- Reports (R2)
- Playwright journeys and usability study

## 3. Features to implement

| ID | Feature | Priority | Release | Acceptance criteria | Tests |
|---|---|---|---|---|---|
| FR-16 | Human Review | Must | R1 | Correction persists, keeps the original value and appears in audit history | TC-FR-16-P, TC-FR-16-N |
| FR-18 | Tender Tracking | Must | R1 | A user sees what is done and pending for 10 concurrent tenders | TC-FR-18-P, TC-FR-18-N |
| FR-25 | Conflict Resolution | Must | R1 | Resolution is audited and go/no-go shows unresolved count | TC-FR-25-P, TC-FR-25-N |
| FR-26 | Company Evidence Repository | Must | R1 | Incorporation certificate and 3 POs are stored, searchable and reusable | TC-FR-26-P, TC-FR-26-N |
| FR-28 | Go/No-Go Brief | Must | R1 | Brief lists every failed mandatory item with source; decision needs an authorised user | TC-FR-28-P, TC-FR-28-N |
| FR-32 | Annexure Progress Tracker | Must | R1 | Status updates in one click and totals are correct | TC-FR-32-P, TC-FR-32-N |
| FR-38 | Deadline and Extension Management | Must | R1 | Extending the date updates tracker and keeps history | TC-FR-38-P, TC-FR-38-N |
| FR-41 | Figure Handling | Should | R1 | A described diagram is usable as evidence with reviewer identity | TC-FR-41-P, TC-FR-41-N |
| FR-48 | Management Reports | Could | R2 | Totals match database queries | TC-FR-48-P, TC-FR-48-N |

**Quality attributes you own:**

| ID | Attribute | Target (proposed) |
|---|---|---|
| NFR-09 | Usability | Reviewer verifies a 90-row table in at most 20% of baseline manual time (stakeholder target); SUS at least 70. |

## 4. Not owned

- API implementation, database and migrations (Mithun)
- Parsing (Darshan)
- Extraction, compliance logic and evaluation (Nahyan)

## 5. Contracts and module boundaries

- **Inputs:** contracts/openapi.yaml; generated TypeScript types; mock API or mock worker; fixtures FX-11 to FX-13
- **Outputs:** Web application, Playwright suite, usability report
- **Allowed paths:** `apps/web/`, `e2e/`
- **Read-only unless reviewed:** `contracts/`, `ADRs/`, the numbered documents, other members' paths

## 6. Dependencies

Mithun for API; contract examples for mock data

## 7. What you can build immediately

All screens using MSW-style mocks from contracts/examples, then the mock worker. No GPU or real AI is needed.

## 8. Must be coordinated

UI needs not in openapi.yaml; evidence bbox format with Darshan; status names with Nahyan

## 9. Phases

P2 shell, P3 review slice, P4 conflicts, P5 compliance table, P6 tracker and brief, P8 usability

## 10. Ordered tasks

| Task | Title | Week | Size | Requirements | Depends on |
|---|---|---|---|---|---|
| T-002 | Stakeholder decision meeting | 1 | S | Gate 1 |  |
| T-401 | App shell and tender workspace | 2-4 | M | FR-18 | T-305 |
| T-402 | Evidence viewer with highlights | 3-5 | L | FR-16 | T-004 |
| T-403 | Requirement review, bulk actions | 4-6 | L | FR-16 | T-402 |
| T-404 | Conflict resolution experience | 6-7 | M | FR-25 | T-403 |
| T-405 | Tracker, deadlines, annexure progress | 5-8 | M | FR-18, FR-32, FR-38 | T-401 |
| T-406 | Go/no-go brief | 8-9 | M | FR-28 | T-404 |
| T-407 | Company evidence library UI | 7-8 | M | FR-26 | T-309 |
| T-408 | Compliance review table | 9-10 | L | FR-14 | T-402 |
| T-409 | Figure description flow | 10 | S | FR-41 | T-402 |
| T-410 | Playwright journeys | 5-12 | L | NFR-09 | T-401 |
| T-411 | Timed usability study, E-10 | 12 | M | NFR-09 |  |

## 11. Decisions already made

React, TypeScript, Vite, TanStack Query, pdfjs-dist, Playwright (Document 04). These are Proposed ADRs, so follow them unless a reviewed ADR changes them.

## 12. Decisions needing approval

Component library choice; role matrix; login confirmation (O-07)

## 13. Acceptance criteria for this package

- Reviewer can verify a requirement against a highlighted source in two clicks
- A 90-row compliance table remains smooth with keyboard navigation
- No critical action happens without a confirmation
- All R1 journeys J1 to J4 pass in Playwright
- Keyboard access and contrast checks pass

## 14. Unit tests

- Formatting of money and dates
- Permission-based rendering
- Highlight coordinate mapping at different zoom levels
- Review reducer and optimistic update rollback

## 15. Integration tests

- Mock worker through to review UI
- 409 conflict shows both values
- Stale banner after addendum

## 16. Test fixtures

FX-11 to FX-14; see `testing/FIXTURES.md`.

## 17. Performance criteria

UI p95 under 500 ms on 500 rows; page jump in evidence viewer under 1 second

## 18. Expected artifacts

apps/web, e2e, screenshots for docs, usability report

## 19. Git and pull requests

Branch `jason/<task-id>-<slug>` from `main`. Keep pull requests small. Include requirement IDs, test evidence and any RTM effect. One review is needed; shared interfaces need a reviewer from the other team.

## 20. Documentation

User guide and UI notes; update Document 08 evidence and any affected ADR.

## 21. Definition of Done

Use Document 10, section 3. A feature that only works on your laptop is not done.

## 22. Final demonstration

From a tender with mock results: open a requirement, inspect the highlighted source, correct it, resolve a conflict, assign tasks, view progress, see the go/no-go brief.

## 23. For your AI coding agent

Read `agents/AGENT_PROJECT_CONTEXT.md`, then the other agent rules, then this file. Stop and ask a human before changing anything outside your allowed paths.
