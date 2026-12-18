# DARSHAN WORK PACKAGE

Status: Proposed, pending Gate 6. Team: Team 2: Document Intelligence and AI Engineering.

**"If I identify myself as Jason, Mithun, Darshan or Nahyan, use only my assigned work package as the implementation ownership baseline. Do not take over another member's assigned scope or modify shared contracts without review and approval."**

## 1. Objective

Deliver a standalone document-processing subsystem that turns messy tender files into a trustworthy CDR, plus deterministic extractors and the worker runtime.

## 2. Module ownership

- intelligence/docintel: triage, parser adapters, OCR, tables, sections, CDR
- Structured extractors: GeM fields, money and dates, table items, checklist
- intelligence/worker: lease loop, checkpoints, runner
- Parser benchmarks and regression
- Annexure split (R2)

## 3. Features to implement

| ID | Feature | Priority | Release | Acceptance criteria | Tests |
|---|---|---|---|---|---|
| FR-02 | Document Processing | Must | R1 | All 318 sample pages produce a schema-valid CDR or an explicit page-level failure | TC-FR-02-P, TC-FR-02-N |
| FR-03 | Document Structure Preservation | Must | R1 | RFP Table A yields 90 question rows with correct numbers; RFP criteria table yields 7 rows with marks summing to 100 | TC-FR-03-P, TC-FR-03-N |
| FR-04 | Tender Metadata Extraction | Must | R1 | All metadata fields of GEM-BOB and GEM-SIDBI match ground truth; estimated value is not_stated in both | TC-FR-04-P, TC-FR-04-N |
| FR-08 | BOM Extraction | Should | R1 | BoB Annexure 15 line items extracted; goods-tender acceptance deferred until a goods sample exists (provisional) | TC-FR-08-P, TC-FR-08-N |
| FR-12 | Compliance Item Generation | Must | R1 | Table A yields 90 items with RA/RC/RD/NA codes in tender order | TC-FR-12-P, TC-FR-12-N |
| FR-23 | OCR and No-Text Page Routing | Must | R1 | GEM-SIDBI key fields match ground truth after OCR | TC-FR-23-P, TC-FR-23-N |
| FR-31 | Required Document Checklist | Must | R1 | The 18 Annexure 01 items appear with status | TC-FR-31-P, TC-FR-31-N |
| FR-33 | Annexure Split and Naming | Should | R2 | 22 BoB annexures output with correct names and no duplicates | TC-FR-33-P, TC-FR-33-N |
| FR-39 | Pausable Resumable Processing | Must | R1 | Killing the worker mid-run loses at most one chunk of work | TC-FR-39-P, TC-FR-39-N |
| FR-47 | Section Pattern Analysis | Could | R3 | Report over 30 tenders is reproducible | TC-FR-47-P, TC-FR-47-N |

**Quality attributes you own:**

| ID | Attribute | Target (proposed) |
|---|---|---|
| NFR-03 | Performance | Benchmarks at 20, 50, 200 pages and the 214-page RFP on the reference laptop; triage brief within 30 minutes; full run within 4 hours (provisional). UI p95 under 500 ms. |
| NFR-13 | Replaceability | Parser, LLM, embedding model or OCR swap needs no change outside its adapter and pack. |
| NFR-16 | Local Operation | Complete core flow works with internet disconnected after install. |

## 4. Not owned

- LLM prompts and compliance logic (Nahyan)
- Application UI or API (Team 1)

## 5. Contracts and module boundaries

- **Inputs:** PDF, DOCX, XLSX; job via worker API
- **Outputs:** canonical-document JSON, quality report, structured requirements, job-result
- **Allowed paths:** `intelligence/docintel/`, `intelligence/worker/`, `eval/parser/`, `fixtures/pdf/`, `fixtures/golden/cdr/`
- **Read-only unless reviewed:** `contracts/`, `ADRs/`, the numbered documents, other members' paths

## 6. Dependencies

Fixtures only for development; Mithun's worker API for integration

## 7. What you can build immediately

CLI: tip-intel parse file.pdf --out cdr.json needs no hub. A small fake hub tests the worker loop.

## 8. Must be coordinated

CDR changes with Nahyan and Jason; bbox units with Jason; worker API with Mithun

## 9. Phases

P1 E-01 and E-02, P2 CDR, P3 worker and GeM extractor, P4 tables and checklist, P8 offline and performance

## 10. Ordered tasks

| Task | Title | Week | Size | Requirements | Depends on |
|---|---|---|---|---|---|
| T-004 | Contracts v1 reviewed; examples | 1-2 | M | NFR-13 |  |
| T-005 | Collect tenders; label ground truth | 1-4 | L | NFR-01, NFR-02 |  |
| T-006 | Finish reading scanned RFP pages for labels | 1-2 | S | NFR-02 |  |
| T-101 | Page triage | 2 | M | FR-23 |  |
| T-102 | Parser adapter interface | 1 | S | NFR-13 | T-004 |
| T-103 | E-01 parser benchmark | 2-3 | M | FR-03 | T-005 |
| T-104 | Worker runtime, lease, checkpoint | 3-4 | M | FR-39 | T-004 |
| T-105 | CDR normaliser | 3-4 | L | FR-02, FR-03 | T-103 |
| T-106 | E-02 OCR benchmark and pipeline | 3-4 | M | FR-23 | T-101 |
| T-107 | Table continuation and validators | 4-6 | L | FR-03 | T-105 |
| T-108 | GeM field extractor | 4-5 | M | FR-04 | T-105 |
| T-109 | Table-to-item extractor | 6-7 | M | FR-08, FR-12 | T-107 |
| T-110 | Checklist extractor | 7 | M | FR-31 | T-105 |
| T-111 | Offline test, E-08 | 12 | S | NFR-16 |  |

## 11. Decisions already made

Python 3.13, adapter interface, CDR v1 schema, Docling as first candidate. These are Proposed ADRs, so follow them unless a reviewed ADR changes them.

## 12. Decisions needing approval

Final parser and OCR after E-01 and E-02; layout model licence check

## 13. Acceptance criteria for this package

- Table A yields 90 rows; criteria table marks sum to 100
- GEM-SIDBI key fields recovered after OCR
- All sample pages schema-valid or explicitly failed
- Repeated headers removed in all 214 RFP pages
- Killing the worker loses at most one chunk

## 14. Unit tests

- Page triage signals
- Money and date parser, including lakh and crore
- Continuation scoring
- Header detection
- Bilingual label matching

## 15. Integration tests

- Fake hub lease to result
- Parser swap passes adapter contract test
- Real hub at M1

## 16. Test fixtures

FX-01 to FX-07, FX-11; see `testing/FIXTURES.md`.

## 17. Performance criteria

Record seconds per page for CPU and GPU; memory use; 214-page run stays within NFR-03

## 18. Expected artifacts

CLI package, benchmark reports, golden CDR, ADR updates

## 19. Git and pull requests

Branch `darshan/<task-id>-<slug>` from `main`. Keep pull requests small. Include requirement IDs, test evidence and any RTM effect. One review is needed; shared interfaces need a reviewer from the other team.

## 20. Documentation

Parser guide and benchmark report; update Document 08 evidence and any affected ADR.

## 21. Definition of Done

Use Document 10, section 3. A feature that only works on your laptop is not done.

## 22. Final demonstration

Run the CLI on the 214-page RFP and the no-text bid, then show Table A intact, coverage report, and resume after killing the worker.

## 23. For your AI coding agent

Read `agents/AGENT_PROJECT_CONTEXT.md`, then the other agent rules, then this file. Stop and ask a human before changing anything outside your allowed paths.
