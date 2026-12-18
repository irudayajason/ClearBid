# Cross-Document Consistency Review

Date: 2 November 2026. Rerun with `python tools/check_consistency.py`.

## Method

IDs, schemas and tests come from one data source, so they cannot drift by copying. A script then cross-checks the files, and Mermaid sources were parsed with Mermaid 11. Human judgement covered the "Manual" rows.

## Matrix

| Check | Against | Method | Result |
|---|---|---|---|
| Requirement IDs | SRS, RTM, tests, work packages, all docs | Script | Pass |
| Original FR-01 to FR-21, NFR-01 to NFR-09 preserved | SRS v0.1 | Script | Pass |
| Component and module names | SRS, RTM, 03 | Generated from requirements; manual review | Pass |
| Data schema | Examples, 05, 06 | JSON Schema validation of 13 examples | Pass |
| Tender states | Schema, 06, 07 | Script | Pass |
| Task states | OpenAPI, 07 | Script | Pass |
| API references | OpenAPI refs, operation IDs | Script. Full OpenAPI linting was not run | Pass |
| Technology versions | 03, 04, 06 | Script for PostgreSQL and Docling; manual for the rest | Pass |
| Team ownership | Requirements, tasks, packages, risks | Script | Pass |
| R1 Must scheduled | SRS, 10 tasks | Script | Pass |
| Scope and release | 01, 02 | Script for R1 count; manual for lists | Pass |
| Test traceability | RTM, catalogue | Script | Pass |
| Architecture diagrams | 21 Mermaid files | Parsed with Mermaid 11; visual review not done | Pass |
| ADR, open question, experiment references | All | Script | Pass |
| Placeholders, false validation claims | All | Script | Pass |
| Document header fields | 10 documents | Script | Pass |
| Stakeholder origin citations | R2 timestamps | Manual sample only | Partial |

## Known issues left visible

| Issue | Location | Treatment |
|---|---|---|
| R1 may be too large | 01, 02, 10 | Cut line defined; needs stakeholder decision |
| Quality targets unapproved | 02, 08 | Marked proposed |
| Login mandatory despite ambiguous meeting | 02, 07, 09 | O-07 |
| Document 02's name says "Final" per your filename, but it is a draft | 02 | Status field says Proposed |
| RFP partly scanned | Source Register | T-006 |
| Schema has `additionalProperties: false` | contracts | Stricter, deliberate; see VERSIONING |
| FR-08 and FR-13 to FR-15 cannot be fully accepted with current samples | 02 | Provisional list in section 14 |
| Compliance-item state names in 07 are richer than `review_status` in schema | 05, 06, 07 | Workflow state `proposed`, `oem_pending` and others live in the workflow module; `review_status` is the AI record's review result. To be confirmed at Gate 4 |
