# P2 Foundation: What Exists and How to Run It

| Field | Value |
|---|---|
| Phase | P2 Foundation (Document 10), run in parallel with P1 |
| Date | 3 November 2026 |
| Tasks | T-301 to T-306 (Mithun), T-401, T-402 (Jason). T-403 not started: it depends on T-307 (week 4-5) |
| Status | **Built and tested locally. Provisional**: contracts v1.0.0 are not frozen (M0), stack choices await Gates 2 and 3 |
| Prepared by | AI assistant; to be reviewed by Mithun and Jason before anything is treated as accepted |

## 1. What runs

| Component | Path | State on 3 Nov 2026 |
|---|---|---|
| PostgreSQL 18 + pgvector 0.8.1 | `deploy/compose.yaml` (`db`) | Running in Docker, port 55432 (5432 was taken on this machine) |
| Hub API (FastAPI) | `apps/api/` | Running in Docker, port 8000; migrations applied on start |
| Mock worker | `tools/mock_worker/`, compose profile `mock` | Running; processed a real upload end to end |
| Web app (React, Vite) | `apps/web/` | Dev server on 5173, proxying `/api` to the hub; also a `mock` mode with no hub |

## 2. Run it

```bash
cp deploy/.env.example deploy/.env
```

Edit `deploy/.env` and set real passwords, then:

```bash
docker compose -f deploy/compose.yaml up -d --build db api
```

```bash
docker compose -f deploy/compose.yaml exec api python -m tip_api.admin org "Acme IT (dev)"
```

```bash
docker compose -f deploy/compose.yaml exec -e TIP_NEW_PASSWORD=<choose one> api python -m tip_api.admin user "Acme IT (dev)" you@acme.test "Your Name" bid_desk,presales,manager
```

```bash
docker compose -f deploy/compose.yaml exec api python -m tip_api.admin worker "Acme IT (dev)" mock-worker parse_document,extract_requirements
```

Put the printed token in `deploy/.env` as `TIP_WORKER_TOKEN`, then:

```bash
docker compose -f deploy/compose.yaml --profile mock up -d mock-worker
```

```bash
npm --prefix apps/web install && npm --prefix apps/web run dev
```

Frontend without any backend (Jason): `npm --prefix apps/web run dev:mock`. A "Mock data" badge is always shown.

## 3. Required behaviour and evidence

| Requirement | How it is met | Evidence |
|---|---|---|
| Workers never access the database | Workers hold only a bearer token for `/api/v1/worker/*`; the worker table is reachable only through a `SECURITY DEFINER` lookup | `intelligence/worker/hub_http.py`; no DB driver in the worker |
| Mock worker uses the agreed contracts | Results are built from `contracts/examples/` and validated against `job-result` v1 before sending | `tools/mock_worker/__main__.py`; `test_mock_worker_end_to_end` |
| Results are schema-validated | Hub validates every result with format checking on; failures return 422 `E_SCHEMA_INVALID` | `test_invalid_result_rejected_with_stable_code` |
| Duplicate submissions are safe | Results keyed on (job, attempt); a replay returns the first outcome; an older attempt gets 409 | `test_lease_contract_and_duplicate_result_is_safe`, `test_lease_expiry_requeues_and_stale_attempt_is_rejected` |
| Job starts are idempotent | `Idempotency-Key` header; same key returns the same job | `test_start_job_is_idempotent` |
| Document versions are immutable | Database trigger rejects UPDATE and DELETE; files stored by SHA-256, written atomically | `test_document_versions_are_immutable` |
| Permission checks server-side | Every endpoint declares a permission from the Document 07 matrix | `test_viewer_cannot_create_or_upload` |
| Organisation isolation tested | Row-Level Security on every client table; the app role owns nothing and cannot bypass RLS; cross-organisation references in results are rejected explicitly because foreign keys bypass RLS | `test_organisation_isolation_api`, `test_organisation_isolation_database` |
| Audit history preserved | Append-only table, hash chain per organisation, written in the same transaction as the change | `test_audit_chain_append_only_and_tamper_evident` (a privileged tamper is detected) |
| Stable error codes | RFC 9457 problem documents validated against `error.schema.json` | `test_login_failure_has_stable_code`, `test_rejected_uploads` |
| Secrets not committed | `.env` git-ignored; passwords generated locally; `check_repo_rules.py` | Repository rules: 0 failures |
| No confidential content in logs | Logs carry method, route template, status, time and trace ID only | `test_logs_do_not_contain_document_content` |

**Test results (3 Nov 2026):** API 22 passed (real PostgreSQL); intelligence 10 passed; web 2 passed, typecheck clean, production build succeeds; migrations upgrade, downgrade and upgrade cleanly.

## 4. Manual end-to-end check (3 Nov 2026)

Signed in through the web app, created a tender, uploaded `RFP-DPDP-29-25.pdf` (214 pages). A `parse_document` job was queued, leased by the mock worker in Docker, and its result was accepted. The tender moved to "Ready for review", and the evidence viewer rendered page 77 of the stored PDF.

**Defect found:** the highlight box is not on the quoted text. The coordinates come from the contract example, which are illustrative, not measured. The viewer draws what it is given correctly; real positions will come from the parser CDR (P1). See CR-12.

## 5. Provisional choices and deviations

| Item | Choice | Why provisional |
|---|---|---|
| Contracts | Built against v1.0.0 | Not frozen; findings CR-9 to CR-14 in `CONTRACTS_PLAN.md` |
| Python types | API validates with JSON Schema directly; generated Pydantic models not added yet | Standards ask for generated types; add with the M0 freeze |
| TypeScript types | Generated from `contracts/schemas` at build time | As required |
| Attempt numbering | A job's `attempt` is the attempt it is on, starting at 1 | The contract requires `attempt >= 1` even for queued jobs (CR-9) |
| Login | Email unique across the install (single organisation per install, ADR-014) | O-01 open |
| New error codes | `E_UNAUTHENTICATED` (401), `E_NOT_FOUND` (404) | Not in Document 06 (CR-11) |
| New endpoint | `GET /api/v1/audit/verify` | Not in `openapi.yaml` (CR-13) |
| Migrations role | The compose owner role is a PostgreSQL superuser | Acceptable for development; production hardening is T-312 and Document 09 |
| Tender state changes | Only the system moves draft → processing → analysis_ready | Full state machine is T-308 (P6), not started |
| Requirement list | Read-only | Review and bulk actions are T-307 and T-403 |

## 6. Not done in P2

T-403 (review actions), T-307 (review service), T-308 (workflow), the Caddy and TLS front end, rate limiting on login, upload virus scanning, backup tooling (T-312), and an import-linter rule in CI.
