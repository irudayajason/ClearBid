# D-014 Improvement loop: triage, regression set and intelligence packs (P7)

| Field | Value |
|---|---|
| Date | 30 Nov 2026 |
| Status | Accepted (built and tested) |
| Contract | 1.13.0 (minor): job type `evaluate_pack`; `GET /feedback`, `POST /feedback/{id}/triage`, `GET /regression-cases`, `GET`/`POST /packs`, `POST /packs/{id}/evaluate`, `POST /packs/{id}/activate`, `POST /packs/rollback`. Jobs carry the active pack in `input.options.pack` and its version in `pack_version` |
| Requirements | FR-43 (feedback), FR-45 (pack versioning); M4 |

## Problem

Review produced corrections, and nothing learned from them. The model, its options and the rule thresholds were constants in code. Changing them changed behaviour silently, and there was no way to check a change against past mistakes or to undo it.

## Decision

1. **Triage (FR-43).**
   - Corrections and rejections are listed with the item, its source and reviewer, and counted by reason code and by extractor (rules, model, GeM fields).
   - An AI steward or manager keeps one as a regression case or dismisses it.
   - A case is the item's first quote and page, plus what the extractor must produce there: an item or no item, and optionally its category, modality and "may reject the bid" flag.
   - A rejected "not a requirement" item defaults to "no item". A case can be dismissed later.
   - Case quotes are tender text, so they live in the database, never in git.
2. **A pack is a versioned set of settings (FR-45).** Only these settings exist; the hub and the worker refuse anything else:
   - the model and its options;
   - skipping contents windows (KI-28);
   - number words in the threshold check (KI-32);
   - the minimum words for a numbered table row to count as an item.

   The hub attaches the active pack to every job it queues and stamps its version on the job. The run manifest records it. The worker applies the settings for one job and restores its own after.
3. **The gate.**
   - `evaluate_pack` runs the rule extractor with the draft's settings on every case's stored document and reports which cases pass.
   - Activation is refused unless the pack's last gate covered every active case and none failed. A new case makes every gate out of date.
   - The previously active pack is retired, not deleted. Rollback reactivates it in one call, and the next job runs with its settings.
   - Rollback restoring the previous behaviour on a fixed fixture is tested in `intelligence/tests/test_packs.py` and `test_evaluate_worker.py`.
4. **Permissions.** `triage.manage` (AI steward, Manager) for feedback and cases. `pack.activate` (AI steward) for packs.

## Consequences and limits

- **The gate covers the rule extractor, not the model pass**, because a model pass costs about 30 seconds a window. A pack that changes the model or its options passes the gate on rules alone. Its effect on the model's output must be measured with E-04 before activation, by a person.
- **No labelled set exists yet (E-04).** The gate protects against regressions on cases reviewers have kept; it is not an accuracy measure.
- **The settings are few on purpose.** More become pack settings only when a correction shows they matter.
