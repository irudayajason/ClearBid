# D-005 Model extraction job, worker read of a stored parse, and `found_by`

| Field | Value |
|---|---|
| Date | 18 Nov 2026 |
| Status | Accepted (developer decision, P4 start; reversible before R1) |
| Closes | KI-16 (workers cannot read a stored CDR) |
| Contract | 1.4.0 → **1.5.0** (minor, additive) |
| Evidence | `NEXT_TASK.md` (recommendation: an endpoint); E-03 (Gemma 4 E4B, about 13 s per window, 98 windows for the RFP); E-05 (only an exhaustive pass sends every obligation sentence to the model) |

## Context

The local-model pass over a full RFP takes about 20-25 minutes on the reference laptop. Running it inside `parse_document` would make every upload wait that long, and re-running it (new prompt, new model) would mean re-parsing. Workers could only download the original bytes (D-001), not the stored canonical document.

The model and the rules find overlapping items. A reviewer needs to know which extractor found each item, and the contract has no field for it.

## Decision

1. **`GET /api/v1/worker/document-versions/{id}/canonical`** returns the latest stored canonical document of a version. It has the same lease rule as `/content` (D-001): 410 unless the worker holds a current lease on a job that lists the version, and 404 for an unknown version or one not yet parsed.
2. **`extract_requirements` jobs** (the type already exists in `JOB_TYPES`) run on parsed documents only. For each listed version, the worker:
   - reads the stored parse and the PDF;
   - runs the rules (D-004) and the model pass;
   - returns the **merged** set for that document.

   The hub's existing rule already supersedes earlier runs on the same document version and carries reviews over, so the merged set replaces the rule-only set from the parse job. Nothing is deleted.
3. **`found_by`**, an optional array on `extracted-requirement`, records which extractors found the item: values `rules`, `model` and `gem_fields`. It is stored in a new nullable column `requirement.found_by`. Older items have none.
4. **The model's output is never evidence on its own.**
   - The model must cite the numbered text unit it read. Its quote must be found in that unit and in the PDF text layer (page, or the cell's own box), or the item is dropped and counted.
   - Numbers in a threshold must appear in the quote (`check_numbers`).
   - Confidence is computed, never taken from the model.
   - Every item starts as `needs_review`.
5. **Merging:** a model quote that overlaps a rule item (one contains the other, after normalising) becomes that rule item, with `found_by: [rules, model]`. The rule's exact sentence and box are kept. The model supplies the category, the modality when the rules said "not stated", `disqualifying`, `proof_required` and a checked threshold.

## Effects

- Requirements: FR-02, FR-05 to FR-12, FR-15, FR-16 (no ID changed). KI-16 closed.
- A later `parse_document` on the same version supersedes the merged set with rules only. Run `extract_requirements` again after a re-parse.
- Files:
  - `contracts/openapi.yaml`, `contracts/schemas/extracted-requirement.schema.json`, `contracts/VERSIONING.md`;
  - migration `0003`;
  - `routers/worker.py`, `routers/core.py`;
  - `intelligence/aiengine/windows.py`, `intelligence/aiengine/extract.py`, `intelligence/worker/__main__.py`;
  - web workspace.

## Not decided here

- The accuracy of the model pass. E-04 needs your RFP labels; AI never creates them.
- Remote model providers (SF-08, Q2). Off; no adapter exists.
