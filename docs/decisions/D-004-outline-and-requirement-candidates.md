# D-004: Document outline endpoint and rule-based requirement candidates

| Field | Value |
|---|---|
| Decision ID | D-004 |
| Question ID | User request of 17 Nov 2026 ("upload the doc and then it parses it into sections, extracts the requirements"); KI-16 (in part) |
| Status | Decided |
| Decided by | Project implementation owner (single developer) |
| Date decided | 2026-11-17 |
| Recorded by | AI assistant |
| Evidence | The request above in the working session of 17 Nov 2026; contract v1 is frozen (D-003), so this change needs a decision |

## Decision

1. **Contract 1.4.0 (minor):** `GET /document-versions/{id}/outline` returns the headings of the latest parse with level and page.
2. **Meaning of existing fields (no schema change):**
   - a heading block's `section_path` ends with the heading itself, and its length is the heading's level, taken from the heading's numbering;
   - `attribute` values `obligation.<category>` mark rule-based requirement candidates.
3. **Requirement candidates are extracted inside the parse job**, for every document that belongs to a tender. This keeps the KI-16 interim choice: no worker endpoint for reading a stored CDR yet. Documents without a tender (company documents, SF-01) are parsed only.
4. **Question-and-answer tables are not requirements.** A numbered table whose header names a clarification, query or the buyer's response (pre-bid replies, or the blank query form in an RFP annexure) is skipped and counted (`skipped_qa_tables`). Pre-bid replies are handled by SF-02 (P5b); their ordinary obligation sentences are still read.
5. **The candidates are not AI output.** They are obligation sentences and numbered compliance-table rows, each quote verified against the PDF text layer (whole page, or the item's own box for table cells). Every one starts as `needs_review`. The local-model pass (P4-01) and its accuracy measurement (E-04, needs labels) follow.

## Effects

- Requirements: FR-02, FR-05 to FR-12 (partly), FR-15, FR-16. No ID changed.
- Files: `contracts/openapi.yaml`, `contracts/VERSIONING.md`, `intelligence/docintel/sections.py`, `intelligence/docintel/obligations.py`, `intelligence/docintel/cdr.py`, `intelligence/worker/__main__.py`, `apps/api/tip_api/routers/core.py`.
