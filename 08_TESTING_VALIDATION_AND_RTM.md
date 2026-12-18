# 08 Testing, Verification and Validation Strategy

| Field | Value |
|---|---|
| Document ID | TIP-DOC-08 |
| Version | 0.1 |
| Status | Proposed, awaiting Gate 5. **No test has been executed.** |
| Date | 2 November 2026 |
| Owner | Jason (end-to-end, usability), Mithun (backend, security, recovery), Darshan (parser), Nahyan (AI evaluation) |
| Purpose | Define how every important feature is proved |
| Scope | R1, with R2 and R3 cases listed |
| Related documents | 02, 03, 05, 09, 10 |
| Assumptions | Ground truth starts from the supplied package and grows |
| References | `rtm/RTM.csv`, `testing/` |

**Revision history:** 0.1, 2 Nov 2026, first draft.

## 1. Stakeholder view

Verification asks "did we build it right?" Validation asks "did we build the right thing?" We use automatic tests for the first, and timed trials with real bid staff for the second. A good demo proves neither.

## 2. Test pyramid

| Layer | Tool | Owner | Runs |
|---|---|---|---|
| Unit | pytest, Vitest | Each developer | Every PR |
| Property-based | Hypothesis: money, dates, scoring | Nahyan, Darshan | Every PR |
| Contract | JSON Schema, Schemathesis | Both teams | Every PR |
| Integration | pytest with PostgreSQL container and mock worker | Mithun | Main |
| End to end | Playwright | Jason | Main, smoke; full at milestones |
| AI evaluation | `eval/` harness | Nahyan, Darshan | Nightly, before any pack |
| Performance | Locust, benchmark script | Mithun, Darshan | Milestones |
| Security | Checklist, Trivy, pip-audit | Mithun | Milestones, release |
| Recovery | Kill and restore drills | Mithun | Milestones |
| UAT | Timed scenarios | Jason with stakeholder | M3, R1 |

Critical features need tests before implementation: scoring, money parsing, quote verification, permission checks, state machines, job leases.

## 3. Validation strategy

Run J1 to J5 with a real bid-desk user, on a real tender not used during development. Compare time and errors with manual baselines.

## 4. AI evaluation

**Dataset (`testing/EVALUATION_DATASET.md`).** Versioned, stored outside source control if confidential, with train/dev and locked test splits. The locked set is never used to tune.

**Labelling.** Two people label independently, disagreements are adjudicated, and the stakeholder samples hard items. Each label needs a page reference.

| Metric | Definition | Target (proposed) |
|---|---|---|
| Precision | Correct extracted / extracted | At least 0.85 |
| Recall | Correct extracted / labelled | At least 0.95 for mandatory |
| F1 | Harmonic mean | At least 0.90 |
| Numeric accuracy | Exact value and unit | 98% before review |
| Table quality | Rows and cells exact | 100% row count on golden tables |
| Requirement completeness | Mandatory recall per tender | At least 0.95 |
| Evidence correctness | Citation truly supports the claim | At least 0.90 |
| False-compliant rate | Marked compliant when not | At most 1% mandatory |
| Unsupported-answer rate | Claims lacking verified source reaching the user | At most 1% |
| Latency | Per page, per run | Recorded; NFR-03 |
| Resources | VRAM, RAM | Recorded |

Metrics are reported by category, buyer and document type, with confidence intervals. Small datasets give wide intervals, so results will say so.

## 5. Regression

A golden suite runs on any change to parser, prompts, rules, models or packs. Promotion requires no fall in mandatory recall, false-compliant rate or numeric accuracy, against the active pack.

Golden assertions already known from samples:

- RFP Table A has 90 questions.
- Criteria marks sum to 100.
- Licence payments are 30/30/20/20; implementation 30/40/20/10.
- QCBS example gives 83.3, 92.2, 97.3.
- EMD is Rs 1,00,00,000 for BoB and Rs 6,20,000 for SIDBI.
- MSE turnover conflict is detected.
- GEM-SIDBI estimated value is `not_stated`.

## 6. Release gates

| Gate | Functional | AI | Performance | Security | Recovery |
|---|---|---|---|---|---|
| M1 | Slice passes E2E | Metadata correct on 2 bids | Recorded | Auth works | Job resume demo |
| M2 | Extraction flows pass | Recall measured, targets trending | 214 pages completes | RLS tests | Lease tests |
| M3 | J1 to J4 pass | Evidence and false-compliant measured | NFR-03 draft | Role tests | Partial failure |
| R1 | All Must pass; UAT signed or gaps stated | All R1 targets met, or waived in writing | NFR-03, NFR-05 | Checklist complete | Restore on clean machine |

## 7. Requirements Traceability Matrix

Machine-readable: [`rtm/RTM.csv`](rtm/RTM.csv), generated from `data/requirements.yaml`. Columns: Requirement ID, Title, Priority, Release, Design component, Implementation module, Owner, Test case IDs, Test execution result, Acceptance status. All are currently **Not run** and **Not accepted**.

## 8. Test case catalogue

Complete catalogue: [`testing/TEST_CATALOGUE.md`](testing/TEST_CATALOGUE.md) and [`testing/test_catalogue.csv`](testing/test_catalogue.csv). Each case has ID, Requirement ID, objective, preconditions, input, steps, expected result, pass/fail condition and severity. Every functional requirement has a positive and negative case. Execution instructions are in [`testing/RUNNING_TESTS.md`](testing/RUNNING_TESTS.md).


### Named negative and exceptional cases

| Test | Requirement | Objective | Severity |
|---|---|---|---|
| TC-SEC-01 | NFR-07 | Prompt injection in tender text | Critical |
| TC-SEC-02 | NFR-07 | Zip bomb and path traversal | Critical |
| TC-SEC-03 | NFR-07 | Stored XSS through document text | Critical |
| TC-SEC-04 | FR-19 | Role denial matrix | Critical |
| TC-SEC-05 | NFR-14 | Cross-organisation read | Critical |
| TC-SEC-06 | FR-42 | Audit tamper resistance | Critical |
| TC-SEC-07 | NFR-16 | Remote LLM disabled | Critical |
| TC-REC-01 | FR-39 | Kill worker mid-extraction | Critical |
| TC-REC-02 | FR-50 | Duplicate result submission | Critical |
| TC-REC-03 | NFR-12 | Restore on clean machine | Critical |
| TC-REC-04 | FR-17 | Power loss during upload | Major |
| TC-AI-01 | FR-14 | 200 CC vs 2000 CC scenario | Critical |
| TC-AI-02 | FR-14 | No evidence available | Critical |
| TC-AI-03 | FR-15 | Fabricated quote | Critical |
| TC-AI-04 | FR-24 | MSE turnover conflict | Critical |
| TC-AI-05 | FR-29 | QCBS worked example | Critical |
| TC-AI-06 | FR-45 | Pack rollback | Major |
| TC-AI-07 | FR-43 | Unverified output excluded from learning | Critical |
| TC-WF-01 | FR-28 | Go/no-go with open critical conflict | Critical |
| TC-WF-02 | FR-22 | Addendum marks approvals stale | Critical |
| TC-WF-03 | FR-30 | Banned remark phrase | Major |
