# D-001: Workers download documents through a lease-bound endpoint

| Field | Value |
|---|---|
| Decision ID | D-001 |
| Question ID | CR-15 |
| Status | Decided |
| Decided by | Project implementation owner (single developer), approving P3-01 |
| Date decided | 2026-11-10 |
| Recorded by | AI assistant |
| Evidence | Approval of the stakeholder-feedback assessment and P3-01 plan in the working session of 10 Nov 2026 ("Approve, start P3-01"). The plan named this contract change as step 1 |

## Question

Workers have no way to read a document's bytes: `/document-versions/{id}/content` requires a user session, and the worker API has no file endpoint. How should a worker obtain the PDF it must parse?

## Answer

Add `GET /api/v1/worker/document-versions/{id}/content` (worker bearer token), as contract 1.1.0. It serves a version only to the worker that currently holds an unexpired lease on a job whose `input.document_version_ids` lists that version. Otherwise it returns 404 `E_NOT_FOUND` (unknown, or another organisation's) or 410 `E_LEASE_EXPIRED` (not leased by this worker).

## Options considered

| Option | Consequence |
|---|---|
| Lease-bound worker endpoint (chosen) | Smallest change; workers still never touch the database; access limited to the job in hand |
| Give workers a user session | Mixes identities; workers could read any tender |
| Shared file store mounted on the worker | Breaks the hub-and-worker boundary (ADR-002); fails over the network |

## Effects

- Requirements: FR-50 (job orchestration), FR-02 (processing). No ID changed.
- Documents to update: `contracts/openapi.yaml` (done), `contracts/VERSIONING.md` (done), `docs/CONTRACTS_PLAN.md` (CR-15 resolved).
- ADRs affected: none (consistent with ADR-002 and ADR-005).
- Tasks affected: P3-01.

## Follow-up

| Action | Owner | Due |
|---|---|---|
| Implement and test the endpoint | Implementation owner | P3-01 |
