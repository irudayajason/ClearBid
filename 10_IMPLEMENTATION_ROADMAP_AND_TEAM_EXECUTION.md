# 10 Implementation Roadmap and Team Execution Plan

| Field | Value |
|---|---|
| Document ID | TIP-DOC-10 |
| Version | 0.1 |
| Status | Proposed, awaiting Gate 6 |
| Date | 2 November 2026 |
| Owner | All four members |
| Purpose | Turn the design into executable work |
| Scope | R0 and R1 in detail; R2 and R3 in outline |
| Related documents | All; work packages in `team_work_packages/` |
| Assumptions | About 13 weeks from kickoff (R2 1:34:10); part-time student capacity is unknown (O-13) |
| References | Generated RTM in `rtm/RTM.csv` |

**Revision history:** 0.1, 2 Nov 2026, first draft.

## 1. Stakeholder view

Weeks are counted from kickoff, not calendar dates, because the start date is unconfirmed. The riskiest questions are answered first. A working end-to-end slice appears by about week 5, not at the end.

## 2. Methodology

**Decision:** your preferred direction, with a refinement: **risk-driven iterations of two weeks, a Kanban board inside each iteration, and V-model verification per feature.**

| Approach | Use |
|---|---|
| Scrum | Too much ceremony; take the two-week demo and review only |
| Kanban | Yes, for flow and work-in-progress limit of 2 per person |
| V-model | Yes, at feature level: tests defined before implementation for critical features |
| Spiral | Yes, for R0: resolve risks before investing |
| Waterfall | No: requirements will move |

**Rhythm:** 15-minute sync twice a week; Team 1 and Team 2 contract check weekly; demo every second Friday; stakeholder review at each milestone.

**Feature cycle:** the 14 steps of your section 8.2, with step evidence recorded on the pull request: requirement, story, acceptance criteria, design, tests, code, unit, integration, regression, review, demo, docs, RTM, approval.

## 3. Definition of Done

- [ ] Requirement ID linked; acceptance criteria met
- [ ] Tests written first for critical features; unit and integration tests pass
- [ ] Contract tests pass; AI regression passes where relevant
- [ ] Error paths handled, with stable codes
- [ ] Security impact considered; permissions tested
- [ ] Reviewed by one person, from the other team for shared interfaces
- [ ] Merged and working in the integration environment, not only on a laptop
- [ ] Docs and RTM updated
- [ ] Demonstrated

## 4. Phases

Your order is kept, with three changes: Phase 1 and 2 overlap, tracker basics move into Phase 3, and minimal learning capture starts in Phase 3 (reasons: Team 1 need not wait for benchmarks, and feedback data cannot be recovered later).

```mermaid
flowchart LR
  P0[P0 Baseline<br/>W1] --> P1[P1 Feasibility<br/>W1-3]
  P0 --> P2[P2 Foundation<br/>W1-3]
  P1 --> P3[P3 Vertical slice<br/>W4-5]
  P2 --> P3
  P3 --> P4[P4 Tender intelligence<br/>W6-7]
  P3 --> P6[P6 Workflow<br/>W6-9]
  P4 --> P5[P5 Compliance<br/>W8-10]
  P5 --> P7[P7 Improvement<br/>W10-11]
  P6 --> P8[P8 Hardening and acceptance<br/>W11-13]
  P7 --> P8
```

| Phase | Objective | Entry | Deliverables | Team | Exit gate |
|---|---|---|---|---|---|
| P0 | Agree baseline | This pack | Reviewed SRS, hardware inventory, dataset labels started | All | Gate 1 |
| P1 | Prove risky parts | P0 under way | E-01 to E-07 reports, ADR updates | Team 2 | Gate 3 |
| P2 | Build foundation | Contracts draft | Repo, CI, scaffolds, DB, mock worker | Team 1 leads | Gate 4 + 5 |
| P3 | End-to-end slice | P1 and P2 base | Upload to reviewed field | All | M1 |
| P4 | Full extraction | M1 | All categories, conflicts, checklist | Team 2, Team 1 UI | M2 |
| P5 | Compliance | M2 | Products, evidence, compliance, export | All | M3 |
| P6 | Workflow | M1 | Roles, tasks, decisions, tracker | Team 1 | M3 |
| P7 | Improvement | M2 | Feedback, packs, regression gate | Nahyan, Mithun | M4 |
| P8 | Hardening | M3 | Security, recovery, UAT | All | Gate 7 |

**Risks and acceptance per phase** appear in Section 8 and in the task table.

## 5. Milestones and integration schedule

| ID | Week | Integration content | Acceptance demonstration |
|---|---|---|---|
| M0 | 3 | Contract freeze v1; mock flow works; R0 results | Gate 3 and 4 review |
| M1 | 5 | Real worker: upload GEM-BOB, extract metadata, display, correct, persist | One tender end to end |
| M2 | 7 | Full RFP package: eligibility, conflicts, checklist | MSE conflict shown with both sources |
| M3 | 10 | Table A mapped with sample documents, tasks, go/no-go, export | Sheet of 90 rows exported |
| M4 | 11 | Pack rollback, regression gate | A corrected case is added and passes |
| RC | 12 | Release candidate on a clean machine | Install, restore, full regression |
| R1 | 13 | UAT with stakeholder | Gate 7 |

## 6. Dependency graph

```mermaid
flowchart TD
  HW[T-001 Hardware inventory] --> E3[T-203 E-03 model benchmark]
  DS[T-005 Ground truth labels] --> E1[T-103 E-01 parser benchmark]
  DS --> E4[T-204 E-04 extraction benchmark]
  CT[T-004 Contracts v1] --> MK[T-305 Mock worker]
  CT --> WK[T-104 Worker runtime]
  E1 --> CDR[T-105 CDR normaliser]
  E3 --> E4
  MK --> UI[T-401 Review UI]
  WK --> SL[M1 slice]
  CDR --> EX[T-205 Extractors]
  EX --> SL
  UI --> SL
  SL --> AN[T-206 Full extraction]
  AN --> RE[T-207 Reconcile]
  RE --> GN[T-406 Go/no-go]
  AN --> CM[T-209 Compliance]
  RT[T-208 Retrieval] --> CM
  CM --> XP[T-314 Export]
```

## 7. Task catalogue

Effort is relative: S up to 2 days, M up to a week, L up to 2 weeks. Each task's acceptance is the listed requirement's criteria, verified by its RTM tests.

| Task | Title | Owner | Team | Week | Size | Requirements | Depends |
|---|---|---|---|---|---|---|---|
| T-001 | Hardware inventory for all four | Mithun | All | 1 | S | NFR-03 | |
| T-002 | Stakeholder decision meeting | Jason | All | 1 | S | Gate 1 | |
| T-003 | Repository, standards, branch rules | Mithun | T1 | 1 | S | NFR-13 | |
| T-004 | Contracts v1 reviewed; examples | Mithun, Darshan, Nahyan | All | 1-2 | M | NFR-13 | |
| T-005 | Collect tenders; label ground truth | Nahyan, Darshan | T2 | 1-4 | L | NFR-01, NFR-02 | |
| T-006 | Finish reading scanned RFP pages for labels | Darshan | T2 | 1-2 | S | NFR-02 | |
| T-101 | Page triage | Darshan | T2 | 2 | M | FR-23 | |
| T-102 | Parser adapter interface | Darshan | T2 | 1 | S | NFR-13 | T-004 |
| T-103 | E-01 parser benchmark | Darshan | T2 | 2-3 | M | FR-03 | T-005 |
| T-104 | Worker runtime, lease, checkpoint | Darshan | T2 | 3-4 | M | FR-39 | T-004 |
| T-105 | CDR normaliser | Darshan | T2 | 3-4 | L | FR-02, FR-03 | T-103 |
| T-106 | E-02 OCR benchmark and pipeline | Darshan | T2 | 3-4 | M | FR-23 | T-101 |
| T-107 | Table continuation and validators | Darshan | T2 | 4-6 | L | FR-03 | T-105 |
| T-108 | GeM field extractor | Darshan | T2 | 4-5 | M | FR-04 | T-105 |
| T-109 | Table-to-item extractor | Darshan | T2 | 6-7 | M | FR-08, FR-12 | T-107 |
| T-110 | Checklist extractor | Darshan | T2 | 7 | M | FR-31 | T-105 |
| T-111 | Offline test, E-08 | Darshan | T2 | 12 | S | NFR-16 | |
| T-201 | LLM client and adapters | Nahyan | T2 | 1-2 | S | NFR-13 | |
| T-202 | Evaluation harness | Nahyan | T2 | 2-3 | M | NFR-01 | T-005 |
| T-203 | E-03 model benchmark | Nahyan | T2 | 2-3 | M | NFR-03 | T-001 |
| T-204 | E-04, E-05 extraction benchmarks | Nahyan | T2 | 3-4 | M | NFR-02 | T-202, T-203 |
| T-205 | Validation chain and metadata fallback | Nahyan | T2 | 4-5 | M | FR-15 | T-105 |
| T-206 | Category extractors | Nahyan | T2 | 5-7 | L | FR-05, FR-06, FR-07, FR-09, FR-10, FR-11 | T-205 |
| T-207 | Reconciliation | Nahyan | T2 | 6-7 | M | FR-24 | T-206 |
| T-208 | E-06, E-07 index and retrieval | Nahyan | T2 | 6-8 | M | FR-14 | T-202 |
| T-209 | Compliance engine, evidence | Nahyan | T2 | 8-10 | L | FR-14, FR-15 | T-208 |
| T-210 | Eligibility rules | Nahyan | T2 | 7-8 | M | FR-27 | T-206 |
| T-211 | Scoring calculators | Nahyan | T2 | 8-9 | M | FR-29 | T-206 |
| T-212 | Intelligence packs | Nahyan | T2 | 10-11 | M | FR-45 | T-202 |
| T-301 | API scaffold, CI, compose | Mithun | T1 | 1-2 | M | FR-17 | T-003 |
| T-302 | Identity, roles, RLS | Mithun | T1 | 2-3 | M | FR-19, NFR-14 | T-301 |
| T-303 | Tender and document services | Mithun | T1 | 2-4 | M | FR-01, FR-22 | T-301 |
| T-304 | Audit service | Mithun | T1 | 2-3 | M | FR-42 | T-301 |
| T-305 | Mock worker, fixture results | Mithun | T1 | 2-3 | S | FR-50 | T-004 |
| T-306 | Job service and worker API | Mithun | T1 | 3-4 | M | FR-50 | T-301 |
| T-307 | Review service and feedback | Mithun | T1 | 4-5 | M | FR-16, FR-43 | T-304 |
| T-308 | Workflow state machines | Mithun | T1 | 5-7 | M | FR-20 | T-302 |
| T-309 | Company and product services | Mithun | T1 | 6-8 | M | FR-13 | T-303 |
| T-310 | OEM confirmation record | Mithun | T1 | 9 | S | FR-37 | T-307 |
| T-311 | Retention and historical records | Mithun | T1 | 10 | S | FR-21 | T-303 |
| T-312 | Backup, restore, upgrade tools | Mithun | T1 | 10-12 | M | NFR-12 | T-301 |
| T-313 | Structured JSON export | Mithun | T1 | 9 | S | FR-40 | |
| T-314 | Compliance sheet export | Mithun | T1 | 9-10 | M | FR-30 | T-209 |
| T-401 | App shell and tender workspace | Jason | T1 | 2-4 | M | FR-18 | T-305 |
| T-402 | Evidence viewer with highlights | Jason | T1 | 3-5 | L | FR-16 | T-004 |
| T-403 | Requirement review, bulk actions | Jason | T1 | 4-6 | L | FR-16 | T-402 |
| T-404 | Conflict resolution experience | Jason | T1 | 6-7 | M | FR-25 | T-403 |
| T-405 | Tracker, deadlines, annexure progress | Jason | T1 | 5-8 | M | FR-18, FR-32, FR-38 | T-401 |
| T-406 | Go/no-go brief | Jason | T1 | 8-9 | M | FR-28 | T-404 |
| T-407 | Company evidence library UI | Jason | T1 | 7-8 | M | FR-26 | T-309 |
| T-408 | Compliance review table | Jason | T1 | 9-10 | L | FR-14 | T-402 |
| T-409 | Figure description flow | Jason | T1 | 10 | S | FR-41 | T-402 |
| T-410 | Playwright journeys | Jason | T1 | 5-12 | L | NFR-09 | T-401 |
| T-411 | Timed usability study, E-10 | Jason | T1 | 12 | M | NFR-09 | |

## 8. Risks by phase

| Phase | Main risk | Contingency |
|---|---|---|
| P1 | 6 GB GPU fails | Bigger GPU, smaller scope, approved cloud path |
| P2 | Contract churn | Freeze at M0; ADR for change |
| P3 | Integration delays | Use mock, shrink field set |
| P4 | Recall below target | Add rules; increase review; hold target honestly |
| P5 | No sample datasheets | Use public datasheets from the RFP domain |
| P6 | Workflow overbuild | Keep manual and simple |
| P8 | Time runs out | Apply cut line in Document 01 |

## 9. Ownership matrix

Generated requirement ownership is in `rtm/RTM.csv`.

| Feature group | Team | Primary | Supporting |
|---|---|---|---|
| Intake, versions | T1 | Mithun | Jason |
| Parsing, OCR, tables, CDR | T2 | Darshan | Nahyan |
| Structured extractors, worker | T2 | Darshan | Nahyan |
| LLM extraction, conflicts, rules | T2 | Nahyan | Darshan |
| Retrieval, compliance, evaluation, packs | T2 | Nahyan | Darshan |
| Review, evidence viewer, tracker, decision UX | T1 | Jason | Mithun |
| API, DB, identity, workflow, audit, jobs, ops | T1 | Mithun | Jason |

## 10. Git workflow

- Trunk-based with short-lived branches: `<name>/<task-id>-<slug>`; `main` is protected.
- `integration` is not a long-lived branch; milestones are tags `m1`, `m2`.
- Pull requests are small, with required CI, plus one review. Contract changes need one approver from each team.
- Commits follow Conventional Commits, with task ID.

## 11. CI/CD

```text
PR: lint, types, unit, contract, schema validation, licence, secrets
main: integration tests with mock worker, Playwright smoke, image build
nightly (GPU laptop or manual): AI regression on fixtures
tag: full regression, security scan, signed images, release notes
```

AI regression needs GPU, so it runs on a self-hosted laptop or manually before milestones.

## 12. Release process

1. Freeze scope.
2. Run the Gate checks in Document 08.
3. Tag a release candidate.
4. Install on a clean machine.
5. Restore a backup.
6. Run UAT.
7. Record sign-off, or the real reason there is none.

## 13. Contingency: hardware and people

- If Nahyan's laptop is weaker than Darshan's, the model benchmark moves to Darshan's machine, with priority booking.
- If Mithun's laptop cannot run Docker well, use Solo profile on another member's machine, or Linux remote.
- Macs cannot use CUDA. Jason uses mock workers, which need no GPU.
- Any member can be absent for a week because work packages include mocks and fixtures.
