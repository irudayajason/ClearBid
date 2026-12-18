# Contracts Plan and v1 Review (T-004)

| Field | Value |
|---|---|
| Task | T-004, owners Mithun, Darshan, Nahyan; weeks 1-2 |
| Status | **Technical pre-review done; team review not held.** Contracts stay at 1.0.0 "Proposed, pending Gate 4" |
| Date | 3 November 2026 |
| Rules | [`contracts/VERSIONING.md`](../contracts/VERSIONING.md) (unchanged) |
| Freeze | Contract freeze v1 at M0, week 3 |

**Update 17 Nov 2026:** every finding below has a decision in [`decisions/D-003-contract-v1-freeze.md`](decisions/D-003-contract-v1-freeze.md), and contract v1 is **frozen at 1.3.0**. No JSON Schema was changed from P0 to the freeze; the changes were to `openapi.yaml`, the tools, examples and Document 06.

## 1. Inventory and ownership

| Contract | File | Owner | Required fields | Producer | Consumer |
|---|---|---|---|---|---|
| Hub API | `openapi.yaml` (26 paths) | Team 1 (Mithun); `/worker/*` joint | n/a | Hub | Web, worker |
| tender | `tender.schema.json` | Team 1 | 5 | Hub | Web |
| document-metadata | `document-metadata.schema.json` | Team 1 | 11 | Hub | Worker, web |
| processing-job | `processing-job.schema.json` | Joint | 9 | Hub | Worker |
| processing-status | `processing-status.schema.json` | Joint | 4 | Worker | Hub, web |
| job-result | `job-result.schema.json` | Joint | 4 | Worker | Hub |
| run-manifest | `run-manifest.schema.json` | Team 2 | 7 | Worker | Hub, eval |
| canonical-document (CDR) | `canonical-document.schema.json` | Team 2 (Darshan) | 8 | docintel | aiengine, viewer |
| extracted-requirement | `extracted-requirement.schema.json` | Team 2 (Nahyan) | 9 | aiengine | Hub, web, eval |
| conflict-record | `conflict-record.schema.json` | Team 2 (Nahyan) | 6 | aiengine | Hub, web |
| compliance-result | `compliance-result.schema.json` | Team 2 (Nahyan) | 10 | aiengine | Hub, web, export |
| evidence-reference | `evidence-reference.schema.json` | Joint | 4 | aiengine | Web viewer (Jason) |
| feedback-correction | `feedback-correction.schema.json` | Joint | 9 | Hub | Packs, eval |
| error | `error.schema.json` (RFC 9457) | Joint | 4 | All | All |

All schemas use JSON Schema 2020-12, `additionalProperties: false` and `$id` under `/contracts/v1/`.

## 2. What was checked on 3 November 2026

| Check | Result | Evidence |
|---|---|---|
| 13 schemas are valid JSON Schema 2020-12 | Pass | `tools/check_consistency.py` |
| One valid example per schema, each passing | Pass, 13 of 13 | `contracts/examples/*.example.json` |
| Invalid examples are rejected | Pass, 6 of 6 | `contracts/examples/invalid/`, `tools/check_contract_examples.py` |
| "Compliant" without evidence is impossible | Pass: schema rule `if status = compliant then evidence minItems 1` | `compliance-result.compliant-without-evidence.invalid.json` |
| Tender states match Document 07 | Pass | `check_consistency.py` |

Checks were run by the AI assistant, not by the owners. They are input to the review, not the review.

## 3. Review meeting (to hold in week 1)

| Item | Who |
|---|---|
| Walk the job lifecycle: job, lease, status, result, manifest | Mithun, Darshan |
| Walk CDR to requirement to evidence to viewer highlight | Darshan, Nahyan, Jason |
| Decide on each finding below: accept, change, or defer | All four |
| Sign the review: one approver per team | Team 1, Team 2 |

Record the outcome as a `D-NNN` decision and a changelog line in `contracts/VERSIONING.md`.

## 4. Findings for review

| ID | Finding | Evidence | Proposal | Version effect |
|---|---|---|---|---|
| CR-1 | `format` keywords (uuid, date-time, uri) are not enforced by the default validator, so bad UUIDs pass | Validators in `tools/` use no format checker | Use `FormatChecker` in all contract tests | None (test change) |
| CR-2 | CDR page `quality.flags` is free text | Triage found pages with CID glyphs and broken Hindi text (GEM-BOB pages 1-5, 7) | Register a flag vocabulary: `no_text_layer`, `garbled_text_layer`, `cid_glyphs`, `mixed_script`, `mostly_image`, `rotated` | Patch if documented; minor if enum |
| CR-3 | CDR `text_source` cannot say "native text, OCR on some regions" | GEM-BOB has a text layer with unreadable Hindi parts | Add `mixed` to the enum | Minor |
| CR-4 | CDR blocks carry no language tag | GeM bids are bilingual; A-08 assumes English-only analysis | Optional `lang` on blocks | Minor |
| CR-5 | `processing-job.attempt` maximum of 3 is a retry policy inside a contract | Schema `maximum: 3` | Keep, or move the limit to configuration | Major if removed |
| CR-6 | `processing-job.input.options` is an untyped object | Schema | Typed options per `job_type` before M0 | Minor |
| CR-7 | `extracted-requirement` has no `schema_version` while jobs and CDR do | Schema | Rely on the run manifest, or add the field | Minor if optional |
| CR-8 | Evidence quotes have no character offsets; verification relies on string matching | `evidence-reference` | Optional `char_start`, `char_end` within the block | Minor |
| CR-9 | `processing-job.attempt` has minimum 1, so a queued, never-run job must still show an attempt | Found building T-306 | Define it as "the attempt the job is on or will run next, starting at 1" in the description | Patch |
| CR-10 | `processing-status` has no `attempt`, so a heartbeat cannot say which attempt it belongs to | Found building T-306 | Optional `attempt` on processing-status | Minor |
| CR-11 | Document 06 has no codes for 401 and 404 | Found building T-302, T-303 | Add `E_UNAUTHENTICATED` and `E_NOT_FOUND` (implemented provisionally) | Document 06 change |
| CR-12 | The `evidence-reference` and `extracted-requirement` examples carry an illustrative bbox for RFP page 77 that is not where the quote is | Seen in the evidence viewer on the real PDF | Mark example coordinates as illustrative, or replace them with measured CDR coordinates after E-01 | Patch |
| CR-13 | No endpoint to verify the audit chain | Found building T-304 | Add `GET /audit/verify` (implemented provisionally) | Minor |
| CR-14 | Foreign keys are checked without Row-Level Security, so a result could cite another organisation's document version | Found building T-306 | The hub checks visibility of every referenced ID (implemented, tested); note it in Document 06 | None |
| CR-16 | `POST /reviews` took a full feedback record, so clients supplied reviewer, organisation, run and time; review state had no read endpoint | Found in P3-03 | **Resolved 15 Nov 2026 (D-002):** review request plus `GET /tenders/{tender_id}/reviews` and `GET /requirements/{id}/history`; `If-Match` required | Minor (1.2.0) |
| CR-15 | Workers cannot download document bytes: the content endpoint needs a user session and the worker API has no file endpoint | Found in the 8 Nov 2026 audit; the mock worker never reads files | **Resolved 10 Nov 2026 (D-001):** `GET /worker/document-versions/{id}/content`, allowed only while the worker leases a job that lists that version | Minor (1.1.0) |

## 5. Breaking-change rules (summary of VERSIONING.md)

| Change | Version | Needs |
|---|---|---|
| Description or example only | Patch | One reviewer |
| New optional field or enum value | Minor | Consumer's generated types updated in the same pull request; both teams if jointly owned |
| Removed, renamed or newly required field; changed meaning; narrowed enum | Major | ADR, both team leads, previous major supported for one release |

After the M0 freeze, any change needs a `contract(...)` commit, an updated example, a negative example where a rule is added, and a changelog line.

## 6. Example directory

| Path | Contents |
|---|---|
| `contracts/examples/<schema>.example.json` | One valid example per schema, generated by `tools/build_examples.py` |
| `contracts/examples/invalid/<schema>.<case>.invalid.json` | Payloads that must be rejected |
| `fixtures/golden/` | Expected real outputs from sample tenders (FX-11 to FX-13), from P1 |
