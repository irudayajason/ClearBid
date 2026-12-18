# D-008 Processing time shown in the portal

| Field | Value |
|---|---|
| Date | 29 Nov 2026 |
| Status | Accepted (developer decision; reversible) |
| Contract | 1.7.0 → **1.8.0** (minor, additive) |
| Evidence | The user wants to upload a new RFP through the portal and measure how long reading and the model check take, before deciding on faster hardware or a cloud model (O-08) |

## Problem

The portal showed only whether a job was running. It did not show when the job was queued, when the worker started it, or how long it took. The run manifest held the start and finish times, but only inside the stored result.

## Decision

1. **The hub records the times on the job.** Migration `0006` adds `job.started_at` and `job.finished_at`.
   - `started_at` is set when the worker's first heartbeat moves the job from leased to running. A retry sets it again.
   - `finished_at` is set when the job succeeds or fails.
   - Earlier jobs get both times from the run manifest of their latest result.
2. **`processing-status` gains optional fields:** `job_type`, `document_version_ids`, `created_at`, `started_at`, `finished_at`. The hub fills them in `GET /tenders/{id}/jobs`. Worker heartbeats do not send them.
3. **The documents list shows the times under each document:**
   - "Read": the parse with the rules, which runs after every upload;
   - "Model check": the local model pass.

   A running job counts up every second. A wait of 10 seconds or more for the worker is shown separately, so queue time is not mistaken for processing time.

## Consequences

- The times are wall-clock times on the worker's machine. They depend on the hardware and on `TIP_MODEL_THREADS`, so a comparison of two runs must name both.
- The upload itself (browser to hub) is not timed. It takes seconds for a typical RFP.
