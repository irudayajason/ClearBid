# Single-Developer Execution Plan (P3 to P8)

| Field | Value |
|---|---|
| Status | **Proposed.** It re-sequences Document 10 for one person; it does not change requirements |
| Date | 8 November 2026 |
| Based on | Document 10 phases and task catalogue, Document 01 cut line, the P0 to P2 audit in `TASK_STATUS.md` |
| Needs decisions | INT-05 (single-developer rules), O-02 (R1 scope), O-13 (hours per week) |

## 1. What changes for one developer, and what does not

**Kept unchanged:** every requirement ID, every phase objective, the architecture, the contracts, the gates, and the Definition of Done.

**Proposed changes** (decision INT-05, not yet taken):

| Area | Document 10 (four people) | Proposed (one person) | Why |
|---|---|---|---|
| Parallel work | P1 and P2 parallel; P4 and P6 parallel; two teams | Strictly sequential phases; one task in progress | One person cannot keep two modules in their head |
| Reviews | Cross-team reviewer; two contract approvers | Self-review checklist (PR template) plus an AI review pass; a decision record for every contract change | No second person |
| Phase order | P4 then P5, with P6 in parallel | P3, P4, **P6a**, P5, P6b, P7, P8 | The go/no-go brief needs only P4 outputs and gives the stakeholder value early; compliance is the largest phase |
| Ground truth | Darshan and Nahyan label in weeks 1-4 | The developer labels a small set inside each phase that needs it | Accuracy cannot be claimed without it; AI must not label |
| Mocks | Team 1 builds on mocks while Team 2 builds AI | Mock worker kept only for UI tests; build real vertical slices | Mocks hide integration problems, as the worker download gap showed |

**Impact on milestones:** M1 stays the next target. M2 (full extraction) follows. The original M3 splits in two: go/no-go first, then compliance and export.

## 2. Phases

### P3 Vertical slice (M1): one tender from upload to a reviewed, corrected field

- **Objective:** one real document flows through the real worker into human review.
- **Tasks:**
  - P3-00 version control;
  - P3-01 real parse worker (T-104, T-105, T-106; CR-15);
  - P3-02 GeM metadata extraction with verified quotes (T-108, T-205);
  - P3-03 review service: approve, correct, original kept, feedback record, audit (T-307 part);
  - P3-04 review UI (T-403 part);
  - P3-05 human labels for GEM-BOB and GEM-SIDBI metadata, plus one browser test (T-005, T-410 part);
  - P3-06 contract decisions and freeze v1.1 (T-004).
- **Dependencies:** P0 to P2 code (in place), the GPU laptop, P3-00.
- **Deliverables:** real worker, metadata items with true page coordinates, a review screen, contract 1.1.0.
- **Tests:**
  - worker download authorisation;
  - coverage guard and OCR merge;
  - review keeps the original and writes audit and feedback;
  - metadata accuracy against human labels;
  - one Playwright journey.
- **Acceptance (M1):**
  - upload GEM-BOB, see its metadata with highlights on the right text, correct one field, reload, and the correction persists with the original kept and an audit entry (FR-04, FR-16, FR-42, FR-43);
  - GEM-SIDBI goes through OCR with every key field shown, labelled low confidence where it came from OCR (FR-23).
- **Complete when:** all of the above are demonstrated and recorded in `IMPLEMENTATION_LOG.md`.

### P4 Full tender intelligence (M2): every requirement category, conflicts, checklist

- **Objective:** a full RFP package yields all requirement categories with evidence, plus conflicts and a document checklist.
- **Tasks:**
  - human labels for RFP pp. 21-33 and 76-80 (T-005, about 2 days);
  - promote windows and the LLM client from `experiments/` into `aiengine` (T-206);
  - category extractors (FR-05 to FR-11);
  - table continuation and validators (T-107);
  - table-to-item extractor (T-109);
  - checklist extractor (T-110);
  - reconciliation and conflicts (T-207, FR-24);
  - conflict resolution UI (T-404, FR-25);
  - addendum versions and affected items (FR-22);
  - E-04 and E-05 part 2 on the labels.
- **Dependencies:** P3.
- **Deliverables:** extraction pipeline, conflict records and UI, checklist, E-04 report, ADR-009 and ADR-010 evidence.
- **Tests:** precision, recall and F1 per category on labels; mandatory recall separately (NFR-01, NFR-02); regression fixtures.
- **Acceptance (M2):**
  - the MSE turnover conflict appears with both sources;
  - Table A gives 90 rows;
  - every extracted item has a verified quote or is dropped and logged;
  - measured recall is reported honestly against the proposed targets.
- **Complete when:** M2 is demonstrated and E-04 is published.

### P6a Decision workflow: state machine and go/no-go

- **Objective:** a Manager can take a go/no-go decision from facts.
- **Tasks:**
  - workflow state machines (T-308; ADR-008);
  - eligibility rules (T-210, FR-27);
  - go/no-go brief (T-406, FR-28);
  - tracker and deadline basics (T-405 part, FR-18).
- **Dependencies:** P4.
- **Tests:** every allowed and denied transition; eligibility rules against labelled eligibility items; brief contents.
- **Acceptance:** go/no-go is recorded with a snapshot and permission check; unknown mandatory items block a "go" without an explicit override.

### P5 Compliance (M3): company and product evidence against requirements

- **Objective:** each requirement gets a compliance status with verified evidence, or "insufficient evidence".
- **Tasks:**
  - company and product services (T-309);
  - evidence library UI (T-407);
  - indexing and retrieval, which is where E-06 and E-07 run (T-208);
  - compliance engine (T-209, FR-14, FR-15);
  - scoring calculators (T-211, FR-29);
  - compliance table UI (T-408);
  - compliance sheet and structured export (FR-30, FR-40);
  - OEM confirmation record (T-310, FR-37, on the cut line).
- **Dependencies:** P4; product datasheets and company documents (O-05).
- **Tests:**
  - the 200 versus 2000 CC case;
  - compliant always has evidence;
  - Recall@10 for exact terms and paraphrase;
  - export round trip.
- **Acceptance (M3):** a sheet of 90 rows is exported; no "compliant" without a verified quote.

### P6b Team workflow

- **Tasks:** tasks and assignments (T-308 continued, FR-20); a user management API and UI (FR-19) with the full role matrix tested; retention (T-311, FR-21).
- **Acceptance:** every role in the matrix passes allow and deny tests.

### P7 Improvement (M4)

- **Tasks:**
  - feedback triage;
  - intelligence packs with regression gate and rollback (T-212, FR-45).
- **Acceptance:** a corrected case is added to the regression set and passes; a pack rolls back.
- **Can be reduced:** keep feedback capture (built in P3) and postpone packs if time runs out.

### P8 Hardening and acceptance (RC, R1)

- **Tasks:**
  - TLS front end (Caddy) and login rate limit;
  - non-superuser migration role;
  - backup, restore and upgrade (T-312, NFR-12);
  - offline test (T-111, E-08, NFR-16);
  - clean-machine install;
  - Playwright journeys (T-410);
  - timed usability study (T-411, E-10);
  - performance on the full package;
  - security review.
- **Acceptance:** Gate 7 checks in Document 08; a stakeholder UAT is recorded.

## 3. Estimates

Units are focused working days of about 6 productive hours. "Integration" covers wiring, end-to-end runs and fixing what breaks between modules.

| Phase | Development | Testing | Integration | Total |
|---|---|---|---|---|
| P3 Vertical slice | 6 | 2.5 | 2 | **10.5** |
| P4 Full intelligence (includes about 3 days of labelling) | 15 | 7 | 4 | **26** |
| P6a Decision workflow | 5 | 2 | 1 | **8** |
| P5 Compliance | 15 | 6 | 4 | **25** |
| P6b Team workflow | 3 | 1.5 | 0.5 | **5** |
| P7 Improvement | 4 | 1.5 | 0.5 | **6** |
| P8 Hardening and acceptance | 6 | 4 | 2 | **12** |
| **Total** | **54** | **24.5** | **14** | **92.5** |

Add 20% contingency (about 18 days) for unknowns: new tender types, model accuracy below target, stakeholder changes.

| Availability | Calendar time for full R1 |
|---|---|
| Full time (5 days a week) | About 22 weeks, roughly 5 months |
| Half time (20 hours a week) | About 33 weeks, roughly 8 months |

**The original 13-week plan assumed four people. It is not achievable by one.** Options to put to the stakeholder (O-02):

1. **R1-lite in about 9-10 weeks full time:** P3 + P4 + P6a. The result reads the tender, shows requirements and conflicts with evidence, and supports go/no-go. Compliance moves to R1.1.
2. **Full R1 with the Document 01 cut line applied** (FR-41, FR-37, advanced FR-29, FR-08 depth): saves about 6-8 days.
3. **Full R1 as specified:** about 5 months full time.

The recommended option is 1, then 2. Go/no-go with trustworthy extraction is the stakeholder's first need. Compliance depends on company and product documents that have not been supplied yet (O-05).

## 4. Working rules for one person

- One task in progress at a time; finish it to its acceptance criteria before starting another.
- Every session starts by reading `PROJECT_CONTEXT.md` and `NEXT_TASK.md`, and ends by updating `TASK_STATUS.md`, `IMPLEMENTATION_LOG.md`, `KNOWN_ISSUES.md` and `NEXT_TASK.md`, then committing.
- GPU work (worker, models, benchmarks) happens on the HP Victus laptop. UI and API work can happen on any device with Docker.
- Label data yourself, in small batches, before you need an accuracy number. Never let AI output become a label.
- Postpone, in this order, if time runs short: P7 packs, the OEM confirmation record, figure descriptions (FR-41), advanced scoring scenarios, the Server deployment profile, and rerank.
