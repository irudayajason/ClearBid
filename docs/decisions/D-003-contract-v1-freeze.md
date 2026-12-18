# D-003: Contract review CR-1 to CR-16 and the freeze of contract v1 at 1.3.0

| Field | Value |
|---|---|
| Decision ID | D-003 |
| Question ID | T-004, P3-06, CR-1 to CR-16, INT-05 (in part) |
| Status | Decided |
| Decided by | Project implementation owner (single developer). With one owner, the two-team approval in `contracts/VERSIONING.md` rule 5 is replaced by this record, pending INT-05 |
| Date decided | 2026-11-17 |
| Recorded by | AI assistant |
| Evidence | "Finish P3" in the working session of 17 Nov 2026; P3-06 in `TASK_STATUS.md` is the contract decision and freeze |

## Decisions

| Finding | Decision | Done in | Version effect |
|---|---|---|---|
| CR-1 Formats not enforced | **Accepted.** Format checks are on in the hub (since P2) and now in `tools/check_consistency.py` and `tools/check_contract_examples.py`; the tools refuse to run without `rfc3339-validator`; two new invalid examples (bad UUID, bad date-time) | 1.3.0 | None (tests) |
| CR-2 Free-text quality flags | **Accepted as a registered vocabulary**, kept as free text in the schema | `contracts/VERSIONING.md` | Patch |
| CR-3 `text_source: mixed` | **Deferred** until OCR is built (SF-09); with no OCR, a page is never mixed | | — |
| CR-4 Language tag on blocks | **Deferred** (A-08: English-only analysis in R1) | | — |
| CR-5 Attempt limit 3 in the schema | **Kept.** It matches NFR-06 ("job retry bounded at 3") and the job state machine | | — |
| CR-6 Untyped job options | **Deferred** until the first job type uses an option (P4) | | — |
| CR-7 No `schema_version` on requirements | **Rejected.** The job and run manifest carry it, and the hub stores items per run | | — |
| CR-8 Character offsets for quotes | **Deferred** to P4, when model quotes need them | | — |
| CR-9 Meaning of `attempt` | **Accepted** as a registered meaning | `contracts/VERSIONING.md` | Patch |
| CR-10 No attempt on heartbeats | **Deferred.** Worker name plus lease checks, and attempt-keyed results, already stop a stale worker from writing (KI-08 stays open, low) | | — |
| CR-11 Codes for 401 and 404 | **Accepted**, together with `E_PRECONDITION_REQUIRED` (428) | Document 06 v0.2 | Document change |
| CR-12 Illustrative example boxes | **Accepted:** examples are marked illustrative; measured positions come only from real CDRs | `contracts/examples/README.md` | Patch |
| CR-13 Audit verification endpoint | **Accepted:** `GET /audit/verify` is now in the contract | `openapi.yaml` 1.3.0 | Minor |
| CR-14 Foreign keys bypass RLS | **Accepted:** rule documented; the hub check is implemented and tested | Document 06 v0.2 | None |
| CR-15 Worker download | Resolved earlier (D-001) | 1.1.0 | Minor |
| CR-16 Review request and state | Resolved earlier (D-002) | 1.2.0 | Minor |

## Freeze

Contract v1 is **frozen at 1.3.0**. Every later change needs:
- a decision record;
- a passing contract test;
- an updated valid or invalid example;
- a changelog line.

Breaking changes also need an ADR and must keep supporting the previous major version for one release (`contracts/VERSIONING.md`).

This meets the M0 criterion "contract v1 frozen". It does **not** close Gate 4, which also needs a git host (O-14) and the single-developer rules (INT-05).

## Deferred findings to revisit

CR-3 and CR-4 when OCR or multilingual work starts; CR-6, CR-8 and CR-10 at the start of P4.
