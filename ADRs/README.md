# Architecture Decision Records

All are Proposed until Gates 2 and 3. None is benchmark-validated.

| ID | Decision | Validation |
|---|---|---|
| [ADR-001](ADR-001-modular-monolith.md) | Use a modular monolith | Not applicable; reviewed by reasoning |
| [ADR-002](ADR-002-hub-and-pull-workers.md) | Hub system of record with pull-based workers | Not yet tested; hub hardware unconfirmed |
| [ADR-003](ADR-003-postgresql-pgvector.md) | PostgreSQL with pgvector and full-text search | Provisional; E-07 tests FTS quality |
| [ADR-004](ADR-004-react-fastapi.md) | Python FastAPI backend and React TypeScript frontend | Not applicable |
| [ADR-005](ADR-005-contract-first-boundary.md) | Team boundary is the worker API and JSON Schemas | Contracts generated and example-validated; not yet integration tested |
| [ADR-006](ADR-006-parser-docling-provisional.md) | Docling as primary parser behind an adapter | Provisional; E-01 run 3 Nov 2026 on one tender (experiments/reports/E-01.md); Gate 3 review pending |
| [ADR-007](ADR-007-ocr-routing.md) | Page-level OCR routing with RapidOCR and Tesseract | Provisional; E-02 run 3 Nov 2026 (experiments/reports/E-02.md); pass criterion not met (6 of 7 key fields); Tesseract not yet run |
| [ADR-008](ADR-008-workflow-state-machines.md) | Explicit state machines instead of a workflow engine | Not applicable |
| [ADR-009](ADR-009-llm-local-adapter.md) | Local LLM through an OpenAI-compatible adapter | Provisional; E-03 run 3 Nov 2026 (experiments/reports/E-03.md); E-04 blocked on labels |
| [ADR-010](ADR-010-exhaustive-extraction.md) | Exhaustive window pass for extraction; retrieval only for evidence | Provisional; E-05 part 1 run 3 Nov 2026: top-10 retrieval reaches 30% of obligation sentences, exhaustive 100% (experiments/reports/E-05.md); part 2 needs labels |
| [ADR-011](ADR-011-hybrid-retrieval.md) | Hybrid retrieval with reranking | Provisional; E-06 not run |
| [ADR-012](ADR-012-intelligence-packs.md) | Versioned intelligence packs and gated improvement | Not yet implemented |
| [ADR-013](ADR-013-human-decides.md) | System never performs critical business actions | Stakeholder direction, to be confirmed |
| [ADR-014](ADR-014-single-org-rls.md) | One organisation per deployment with RLS from day one | Not yet tested |
