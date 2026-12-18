# 06 Database, Data Model and API Specification

| Field | Value |
|---|---|
| Document ID | TIP-DOC-06 |
| Version | 0.2 |
| Status | Proposed, awaiting Gate 4 |
| Date | 2 November 2026 |
| Owner | Mithun, with Darshan and Nahyan for shared schemas |
| Purpose | Establish data contracts between teams |
| Scope | R1 schema, API and shared JSON contracts |
| Related documents | 02, 03, 05, 07 |
| Assumptions | PostgreSQL 18 with pgvector 0.8 (ADR-003) |
| References | `contracts/openapi.yaml`, `contracts/schemas/` |

**Revision history:** 0.1, 2 Nov 2026, first draft. 0.2, 17 Nov 2026, contract freeze 1.3.0 (decision D-003): error codes for 401, 404 and 428; foreign keys and RLS rule; review tables (migration 0002).

## 1. Stakeholder view

Every fact the system holds links back to a tender, a document version and a person or process. Nothing is overwritten silently.

## 2. Entity relationships

```mermaid
erDiagram
  ORGANIZATION ||--o{ APP_USER : has
  ORGANIZATION ||--o{ TENDER : owns
  APP_USER }o--o{ ROLE : granted
  TENDER ||--o{ DOCUMENT : contains
  DOCUMENT ||--o{ DOCUMENT_VERSION : versions
  DOCUMENT_VERSION ||--o| CANONICAL_DOCUMENT : parsed_to
  TENDER ||--o{ REQUIREMENT : has
  REQUIREMENT ||--o{ EVIDENCE_REF : cites
  TENDER ||--o{ CONFLICT : has
  REQUIREMENT ||--o{ COMPLIANCE_RESULT : assessed_by
  COMPLIANCE_RESULT ||--o{ EVIDENCE_REF : cites
  PRODUCT }o--|| OEM : made_by
  PRODUCT ||--o{ DOCUMENT : described_by
  ORGANIZATION ||--o{ COMPANY_EVIDENCE : holds
  TENDER ||--o{ TASK : tracks
  TENDER ||--o{ CHECKLIST_ITEM : requires
  TENDER ||--o{ DECISION : records
  TENDER ||--o{ JOB : runs
  JOB ||--o{ RUN_MANIFEST : produces
  FEEDBACK }o--|| APP_USER : by
  AUDIT_EVENT }o--|| ORGANIZATION : in
```

**Entity notes:** EMD is not a separate table: it is `requirement` rows with category `emd`, avoiding a second source of truth. Eligibility items likewise use `category='eligibility'`. Departments are a user attribute in R1, since no requirement needs a department hierarchy.

## 3. Table specifications

All tables have `id uuid PK` and, where owned by a client, `organization_id uuid NOT NULL` with Row-Level Security. Timestamps are `timestamptz`.

**Foreign keys and RLS (CR-14, D-003):** PostgreSQL checks foreign keys without Row-Level Security, so a reference can point at another organisation's row. The hub therefore checks that every ID a worker result cites is visible to the organisation before writing it (`routers/worker.py::_visible_versions`, tested).

| Table | Key columns | Constraints and indexes |
|---|---|---|
| organization | name, settings jsonb | unique(name) |
| app_user | email, display_name, password_hash (null for Google-only accounts, D-017), department, is_active, phone, phone_verified_at, google_sub (D-017) | unique(organization_id, lower(email)); unique(google_sub) when not null |
| otp_challenge | user_id, purpose (login, enroll), phone, code_hash, attempts, sends, expires_at, consumed_at; 6 digits, 5 minutes, 5 tries (D-017) | PK(id) |
| ai_setting | one row per organisation: provider, base_url, model, api_key_enc (encrypted, never returned), key_hint, use_for_extraction, use_for_summaries, use_for_compliance, parallel (D-016) | PK(organization_id) |
| document_summary | document_version_id, payload jsonb (`document-summary`: detected type, facts with page and quote, AI summary), run_id (D-016) | PK(document_version_id) |
| role, user_role | code; user_id, role_id | PK(user_id, role_id) |
| tender | reference, title, buyer, portal, state, prebid_at, submission_at, opening_at, row_version | unique(organization_id, reference) when not null; index(state, submission_at) |
| tender_date_history | tender_id, field, old_at, new_at, reason, source_version_id. Built as audit events `tender.date_change` (D-010) | index(tender_id) |
| tender_transition | tender_id, from_state, to_state, reason, portal_reference, actor_id, at; append-only (D-011) | index(tender_id, id) |
| document | tender_id null (library documents have none), product_id (D-012), doc_type, type_source (user, detected, pending; D-016), display_name; for library documents category, folder, valid_to, category_source (rules, user) (D-018) | index(tender_id) |
| document_version | document_id, version_no, sha256, storage_key, mime, size_bytes, supersedes_version_id, effective_at, source_url | unique(document_id, version_no); index(sha256) |
| canonical_document | document_version_id, schema_version, parser_name, parser_version, storage_key, coverage jsonb | unique(document_version_id, parser_name, parser_version) |
| job | job_type, tender_id, state, attempt, max_attempts, input jsonb, checkpoint jsonb, lease_owner, lease_expires_at, idempotency_key, pack_version | unique(idempotency_key); partial index on queued state |
| run_manifest | job_id, payload jsonb | index(job_id) |
| requirement | tender_id, document_version_id, superseded_by_version (D-010), category, subcategory, attribute, text, normalized jsonb, modality, disqualifying, marks, proof_required jsonb, response_scheme, order_key, confidence, needs_review, review_status, reviewed_value jsonb, is_superseded, run_id, row_version | index(tender_id, category); index(review_status) |
| evidence_ref | owner_type, owner_id, document_version_id, page, bbox, block_id, table_id, row_no, quote, verification | index(owner_type, owner_id); index(document_version_id, page) |
| conflict | tender_id, attribute, severity, status, resolution, resolved_by, values jsonb | index(tender_id, status) |
| checklist_item | tender_id, document_version_id, grp, name, serial, form_ref, for_requirement, status, owner, note, order_key, payload jsonb, is_superseded, run_id, row_version, updated_by (D-007) | index(tender_id) |
| amendment | tender_id, document_version_id, kind, payload jsonb, status, note, acknowledged_by, is_superseded, run_id, row_version (D-010) | index(tender_id) |
| amendment_link | amendment_id, requirement_id, basis (text, clause, page_text, page), score; recomputed when items change (D-010) | PK(amendment_id, requirement_id) |
| compliance_result | tender_id, requirement_id, subject_type, subject_id, status, response_code, remark, reasoning, confidence, needs_review, review_status, reviewed_value, oem_state, oem_document_version_id, is_superseded, run_id, row_version (D-012) | index(tender_id, requirement_id) where current |
| oem | name | unique(organization_id, name) |
| product | name, oem, model, category, notes, is_active (D-011; OEM is a text field in R1) | unique(organization_id, lower(name), lower(model)) |
| company_evidence | kind, title, fact jsonb (amount, period, date, count, client), document_version_id, page, valid_from, valid_to, tags, product_id, is_active, row_version (D-011) | index(kind, valid_to) |
| evidence_chunk | document_version_id, page, bbox, block_id, table_id, text, tsv tsvector (generated), index_version; embedding not yet added (D-012). Since D-018 tender documents are indexed too, for search and questions | GIN(tsv); index(document_version_id) |
| tender_chat | tender_id, user_id, question (2 to 2000 characters), answer jsonb (status, answer, checked citations, model); append-only (D-018) | index(tender_id, created_at) |
| tender_library_link | tender_id, document_id, linked_by, linked_at: company documents gathered for a tender (D-018) | PK(tender_id, document_id) |
| checklist_item | tender_id, name, required_filename, kind, assignee_id, status, document_version_id, sources jsonb | unique(tender_id, required_filename) |
| task | tender_id, title, item_type, item_id (one item per task, D-013), assignee_id, created_by, due_at, state, note, row_version | index(assignee_id, state); index(tender_id, state) |
| task_event | task_id, from_state, to_state, actor_id, comment, at; append-only (D-013) | index(task_id, id) |
| retention_request | tender_id, reason, requested_by, state, decided_by, decision_note (D-013); tender.purged_at marks deleted files | none |
| task_item | Not built: one item per task instead (D-013) | |
| decision | tender_id, decision, rationale, override_reason, decided_by, snapshot jsonb; append-only (D-011) | index(tender_id, decided_at) |
| feedback | target_type, target_id, action, before, after, reason_code, comment, reviewer_id, run_id, share_scope | index(reason_code, created_at) |
| intelligence_pack | version, settings jsonb, notes, state (draft, active, retired), gate jsonb, evaluated_at, activated_by (D-014) | unique(organization_id, version); one active per organisation |
| feedback_triage | feedback_id, state (new, regression, dismissed), note, triaged_by (D-014) | PK(feedback_id) |
| regression_case | feedback_id, document_version_id, page, quote, expected jsonb, is_active (D-014); tender text, database only | unique(feedback_id) |
| worker | name, token_hash, capabilities, last_seen_at | unique(name) |
| audit_event | occurred_at, actor_type, actor_id, action, entity_type, entity_id, before, after, trace_id, prev_hash, hash | No update or delete grants; index(entity_type, entity_id) |

## 4. Data dictionary conventions

| Type | Rule |
|---|---|
| Money | `numeric(18,2)` in INR; original text kept in the quote |
| Percent | `numeric(7,4)` |
| Date semantics | Stored UTC, displayed IST |
| Enum | Text plus CHECK, for simpler migration |
| Long text | Verbatim, never trimmed |
| Files | Stored as `sha256/<hash>`, immutable |

## 5. Audit and versioning

- `audit_event` rows form a hash chain, so tampering is detectable.
- A reviewed value lives beside the original AI value. The original is never overwritten.
- Requirements are immutable per run. A new run creates new rows and maps review decisions by attribute and quote where they match; unmatched ones return to review.

## 6. Migrations

Alembic, one linear history, reviewed in pull requests. Expand first, migrate data, then contract later. Every migration has a tested downgrade or a documented restore path. CI runs upgrade from empty and from the prior release snapshot.

## 7. Retention

Tender data is kept indefinitely by default until the organisation sets a policy (open question O-11). Worker temp copies are deleted on job completion. Failed-job temp files live at most 24 hours. Delete actions need administrator approval and leave an audit trail. Since D-018 a manager or administrator can delete a whole tender with `DELETE /tenders/{id}` after typing its title: the SECURITY DEFINER function `delete_tender` removes the tender and every row made from it, including otherwise immutable rows (decision, feedback, job_result, task_event, tender_transition, document_version); `audit_event` is never deleted and records the deletion.

## 8. API

Full contract: [`contracts/openapi.yaml`](contracts/openapi.yaml), OpenAPI 3.1.

| Group | Key endpoints | Auth | Owner |
|---|---|---|---|
| identity | `POST /auth/login`, `GET /users/me` | Public, session | Mithun |
| tenders | `GET/POST /tenders`, `GET /tenders/{id}`, `POST /tenders/{id}/transitions` | Session | Mithun |
| documents | `POST /tenders/{id}/documents`, `GET /document-versions/{id}/content` | Session | Mithun |
| analysis | `POST /tenders/{id}/jobs`, `GET /tenders/{id}/jobs` | Session | Mithun |
| review | `GET /tenders/{id}/requirements`, `POST /reviews`, `POST /conflicts/{id}/resolve` | Session | Mithun |
| compliance | `GET /tenders/{id}/compliance-results` | Session | Mithun |
| decision | `POST /tenders/{id}/decision` | Session + permission | Mithun |
| tasks | `GET/POST /tasks`, `POST /tasks/{id}/transitions` | Session | Mithun |
| desk (D-018) | `DELETE /tenders/{id}`, `GET /tenders/{id}/trust`, `GET /tenders/{id}/search`, `GET/POST /tenders/{id}/chat`, `GET/POST /tenders/{id}/library`, `GET /search`, `POST /company/documents/{id}/category` | Session + permission | Mithun |
| worker | `POST /worker/jobs/lease`, heartbeat, checkpoint, result | Worker token | Joint |

**Conventions**

| Topic | Rule |
|---|---|
| Versioning | URL `/api/v1`; breaking changes create `/api/v2` |
| Errors | RFC 9457 `application/problem+json` with a stable `code` |
| Validation | 422 with field errors |
| Pagination | `cursor` + `limit` (at most 200) |
| Async | 202 + job; clients poll every 3 to 5 seconds. SSE may come later |
| Concurrency | `If-Match` row version; 409 on mismatch; 428 if missing |
| Idempotency | `Idempotency-Key` on creates and job starts |
| Limits | Login limited; upload size limited |

**Standard error codes**

| Code | HTTP | Retryable |
|---|---|---|
| `E_VALIDATION` | 422 | No |
| `E_UNSUPPORTED_TYPE`, `E_ENCRYPTED`, `E_CORRUPT`, `E_TOO_LARGE`, `E_UNSAFE_ARCHIVE` | 415 or 422 | No |
| `E_FORBIDDEN` | 403 | No |
| `E_CONFLICT_STATE`, `E_STALE_VERSION` | 409 | After refresh |
| `E_LEASE_EXPIRED` | 410 | No |
| `E_PARSER_FAILED`, `E_OCR_FAILED` | Job error | Yes |
| `E_LLM_UNAVAILABLE`, `E_OUT_OF_MEMORY` | Job error | Yes |
| `E_SCHEMA_INVALID` | Job error | No |
| `E_INTERNAL` | 500 | Yes |
| `E_UNAUTHENTICATED` | 401 | No (sign in) |
| `E_NOT_FOUND` | 404 (also for another organisation's data) | No |
| `E_PRECONDITION_REQUIRED` | 428 (If-Match missing) | After adding If-Match |
| `E_GONE` | 410 (file deleted under the retention policy, D-013) | No |
| `E_RATE_LIMITED` | 429 (too many failed sign-ins; see Retry-After, D-015) | After the wait |

## 9. Shared JSON contracts

| Schema | Used for | Owner |
|---|---|---|
| `tender` | Tender data | Team 1 |
| `document-metadata` | Document metadata | Team 1 |
| `processing-job`, `processing-status`, `job-result` | Job handling | Joint |
| `canonical-document` | CDR | Team 2 (Darshan) |
| `extracted-requirement`, `conflict-record`, `compliance-result` | Intelligence output | Team 2 (Nahyan) |
| `checklist-item` | Bid checklist (FR-31, FR-32; D-007) | Joint |
| `amendment` | Corrigendum amendments and the items they touch (FR-22; D-010) | Joint |
| `document-summary` | Upload fast lane: detected type, facts read by code, AI summary labelled as AI (D-016) | Joint |
| `evidence-reference` | Source location | Joint |
| `feedback-correction` | Review feedback | Joint |
| `run-manifest` | Reproducibility | Team 2 |
| `error` | Errors | Joint |

Rules live in [`contracts/VERSIONING.md`](contracts/VERSIONING.md). Example payloads are in `contracts/examples/`, and CI validates them.
