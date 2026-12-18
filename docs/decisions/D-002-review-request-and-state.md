# D-002: Review requests carry only the decision; review state has its own endpoint

| Field | Value |
|---|---|
| Decision ID | D-002 |
| Question ID | P3-03 contract check (new finding CR-16) |
| Status | Decided |
| Decided by | Project implementation owner (single developer), approving P3-03 |
| Date decided | 2026-11-15 |
| Recorded by | AI assistant |
| Evidence | "Start P3-03" in the working session of 15 Nov 2026. `NEXT_TASK.md` step 1 required recording any contract change as a decision first |

## Question

Contract 1.1.0 declared the `POST /reviews` request body as a full `feedback-correction` record. That record includes `reviewer_id`, `organization_id`, `run_id` and `created_at`, so a client could claim to be another reviewer or organisation. The requirement list must match the worker contract `extracted-requirement`, which has no fields for the reviewed value or the row version that `If-Match` needs. How should reviews be submitted and read?

## Answer

Contract 1.2.0 (minor):

1. `POST /reviews` takes a review request: `target_type`, `target_id`, `action`, `after`, `reason_code`, `comment`, `share_scope`. The server sets reviewer, organisation, run and time. The response is still a schema-valid `feedback-correction` record.
2. `If-Match` (the item's `row_version`) is required: missing returns 428 `E_PRECONDITION_REQUIRED`; stale returns 409 `E_STALE_VERSION`.
3. `GET /tenders/{tender_id}/reviews` returns hub-side review state per current item (status, reviewed value, reviewer, time, row version).
4. `GET /requirements/{id}/history` returns every feedback record for one item.

No JSON Schema changes. `extracted-requirement` stays the worker's output, unchanged.

## Options considered

| Option | Consequence |
|---|---|
| Review request plus separate state endpoint (chosen) | Identity always comes from the session; the worker contract stays untouched |
| Keep the full feedback record as request, overwrite server fields | Accepts fields only to ignore them; confusing and easy to get wrong |
| Add review fields to `extracted-requirement` | Mixes hub state into the worker's contract (a Team 2 schema); needs a schema change |

## Effects

- Requirements: FR-16, FR-42, FR-43, FR-19. No ID changed.
- Documents: `contracts/openapi.yaml`, `contracts/VERSIONING.md` (done); Document 06 error codes gain `E_PRECONDITION_REQUIRED` (pending P3-06 contract review).
- Tasks: P3-03, P3-04.
