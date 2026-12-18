# Stakeholder Feedback Integration (SF-01 to SF-13)

| Field | Value |
|---|---|
| Status | **Assessment for review. Nothing is implemented, and no requirement in `data/requirements.yaml` has been changed** |
| Date | 8 November 2026 |
| Source | Stakeholder feedback after the design presentation, relayed by the project lead on 8 Nov 2026. No minutes or email are on file yet: attach them as evidence in `docs/decisions/` |
| Inputs | Documents 01 to 10, `data/requirements.yaml`, `apps/api/migrations/versions/0001_foundation.py`, `intelligence/`, test results of 8 Nov 2026 |
| Benchmark IDs | New experiments are numbered B-01 to B-07 here; they become E-numbers only when Document 04 is updated |

## A. Interpretation

"Confirmed" means the stakeholder stated it as a requirement. "Suggestion" means a proposed approach the team should evaluate.

| ID | In plain terms | Confirmed requirement | Suggestion or assumption |
|---|---|---|---|
| SF-01 | One shared library of company, OEM and product documents, processed once, reused by every tender, searched by AI with sources | Reusable repository; evidence traceable to source; no unverified AI content in it; versioning | The exact chunk, embed, retrieve flow |
| SF-02 | After pre-bid, record questions and official answers, find which requirements they touch, and re-check evidence | Record queries and answers; keep question, clarification and corrigendum distinct; optional stage, never a prerequisite | Automatic mapping to requirements |
| SF-03 | Several Pre-Sales people split one tender's technical items, with owners, progress and a final reviewer | Multiple users per tender; owner per item; no silent overwrite; consolidated review | None |
| SF-04 | Before investing effort, estimate the technical score per criterion from company evidence and compare it with the qualifying threshold | Per-criterion estimate; deterministic arithmetic; missing-evidence requests; human decides | The example table (illustrative only) |
| SF-05 | Upload a turnover sheet; the system checks each figure against audited documents and shows match or mismatch for approval | Excel kept unchanged; per-value source; human approval before use | That AI extracts the document figures |
| SF-06 | Company data and tender data are kept apart logically but searchable together where allowed | Separation; reuse; no needless duplication | Physical folder layout (explicitly not required) |
| SF-07 | PostgreSQL is mandatory | **Confirmed, mandatory** | None |
| SF-08 | A company may plug in its own Claude or other API key for some tasks; local AI stays the default and nothing paid is required | Optional, disable-able, secure keys, visible errors, same validation pipeline | Which tasks go remote; which provider first |
| SF-09 | OCR is not the immediate focus; get text PDFs working first; report scanned pages honestly | Text-first; keep existing OCR code; report limitations | None |
| SF-10 | Measure whether Docling is better than simpler parsing or than giving raw text to a local model | Measured comparison, not guesses | That "LLM reads raw document" is a parser alternative (it is a different job: see F) |
| SF-11 | Docling, then chunks, then embeddings in pgvector, then retrieval, then Gemma, with validation and review | Traceability; exhaustive extraction kept where completeness matters; benchmark chunking and embeddings | Using retrieval for requirement extraction (see conflict C-2) |
| SF-12 | One product, configured per company, never a fork per company | One codebase; per-company data and settings; isolation | Whether this means one hosted instance for many companies (unclear: Q3) |
| SF-13 | Compare RFP versions, describe each change, classify it into a recurring pattern, and check its relevance to the company, without calling it an error | Diff of versions; change categories; human review; changes are not errors | Separate pattern database (to be evaluated) |

## B. Mapping to the existing design

| ID | Existing module | Requirements | Tables (Doc 06 design / built) | APIs (openapi / built) | Workflow | Phase |
|---|---|---|---|---|---|---|
| SF-01 | `company`, `products` modules; aiengine retrieval (Doc 05 C2-C5) | FR-13, FR-14, FR-15, FR-26, NFR-10, NFR-13 | `company_evidence`, `oem`, `product`, `evidence_chunk` (designed, **not built**); `document` with `doc_type` company/product (built) | `/company/evidence`, `/products` (in openapi, **not built**) | Doc 07 swimlane: Pre-Sales uploads product documents | P5 |
| SF-02 | documents, workflow | FR-22, FR-35 (R2), FR-38 | `tender.prebid_at` (built); `doc_type` `prebid_reply`, `corrigendum` (built); no query entity | None | Doc 07 section 5 pre-bid sub-process; addendum flags affected items | P4 (versions), R2 (drafts) |
| SF-03 | workflow, review | FR-16, FR-19, FR-20, FR-32 | `task`, `task_item` (designed, **not built**); `row_version` on tender and requirement (built, not enforced) | `/tasks`, `/tasks/{id}/transitions` (openapi, **not built**) | Doc 07 section 6 task lifecycle; reassign; reviewer approve | P6 |
| SF-04 | aiengine eligibility and scoring (Doc 05 C6-C8); go/no-go | FR-12, FR-27, FR-28, FR-29 (Should) | `requirement.marks` (built); no criterion or estimate table | `/tenders/{id}/decision` (openapi, not built) | Doc 05 C7: brief lists "estimated marks by criterion" | P4 (extract), P5 (evidence), P6 (brief) |
| SF-05 | company module; eligibility rules | FR-26, FR-27, NFR-01 | `company_evidence.fact jsonb` (designed); no financial record table | None | Doc 05 C6: turnover averages checked in code | P5 |
| SF-06 | documents, storage | FR-01, FR-13, FR-22, FR-26 | `document.tender_id` nullable (built); `owner_type`, `owner_id` (designed, **missing from the built migration**) | Upload exists only under `/tenders/{id}/documents` | Content-addressed file store, deduplicated by hash (built) | P5 |
| SF-07 | Whole hub | NFR-14, ADR-003 | All 16 tables, RLS, `vector` extension (built) | All | None | Done (P2) |
| SF-08 | aiengine LLM client (Doc 05 C1) | NFR-04, NFR-13, NFR-16, O-08, TH-07 (Doc 09) | `organization.settings jsonb` (built) | None | `allow_remote_llm=false` admin flag (designed) | P4 (interface), P8 (hardening) |
| SF-09 | docintel OCR routing | FR-02, **FR-23 (R1 Must)** | CDR `text_source`, quality flags (built) | None | Triage routes no-text pages to OCR | P3, P8 |
| SF-10 | docintel parsers | FR-02, FR-03, NFR-03, NFR-13 | None | None | None | P3/P4 benchmark |
| SF-11 | docintel, aiengine | FR-05 to FR-11, NFR-02, ADR-010, ADR-011 | `evidence_chunk` (designed) | None | Exhaustive windows for extraction; retrieval for evidence | P4, P5 |
| SF-12 | Deployment, settings, RLS | ADR-014, NFR-14, O-01 | `organization.settings` (built) | None | One organisation per deployment (Doc 03 section 13) | P6, P8 |
| SF-13 | Versions, reconciliation, packs | FR-22, FR-24, FR-46 (R3), FR-47 (R3) | `conflict` (built); attribute keys such as `turnover.min` (designed) | None | Addendum flags affected items; no automatic winner | P4 (diff), R3 (patterns) |

## C. Implementation audit (evidence from code and tests, 8 Nov 2026)

| ID | Classification | Evidence |
|---|---|---|
| SF-01 | **PARTIALLY IMPLEMENTED** (foundations only); design ALREADY COVERED, with gaps | Built: `CREATE EXTENSION vector`, `doc_type` company and product values, hash dedupe within a tender (`test_upload_versions_and_dedupe`). Not built: chunk, embedding and evidence tables; any retrieval code. Design gaps: reuse across tenders without re-processing; invalidating embeddings when a document is superseded |
| SF-02 | **NEW ENHANCEMENT** on a covered base | Built: `prebid_reply` and `corrigendum` document types; `prebid_at`. Not built: query and answer records, requirement links, reassessment flags |
| SF-03 | **ALREADY COVERED** in design; **not implemented** | Doc 06 `task` and `task_item`; Doc 07 lifecycle. No code. `row_version` columns exist but no `If-Match` check. Missing from design: tender team membership, comments |
| SF-04 | **PARTIALLY COVERED** (FR-29 formula, C7 "estimated marks"); **NEW ENHANCEMENT** for evidence-based per-criterion estimates, statuses, threshold and missing-evidence requests | Built: `requirement.marks` column only. E-01 shows the criteria table marks are recoverable with Docling (7 criteria sum to 100) |
| SF-05 | **NEW ENHANCEMENT** | XLSX uploads are accepted and stored (`storage.py::sniff`), nothing reads them. No financial table |
| SF-06 | **PARTIALLY IMPLEMENTED** | `document.tender_id` nullable in the built schema; file store deduplicates by hash. No company-level upload API or UI; Doc 06 `owner_type` and `owner_id` columns not in the migration |
| SF-07 | **ALREADY IMPLEMENTED** and verified | PostgreSQL 18 + pgvector 0.8.1 in Compose; Alembic up, down and up tested; RLS isolation tests pass (22 API tests, 8 Nov 2026) |
| SF-08 | **PARTIALLY IMPLEMENTED** (interface); design ALREADY COVERED | `aiengine/llm.py` has an `LLMAdapter` protocol and one `OllamaAdapter`. No remote adapter, no key handling, no settings or audit of remote use. Design: Doc 05 C1, Doc 09 TH-07 |
| SF-09 | **CONFLICT** with FR-23 (R1 Must); existing OCR code kept | `docintel/ocr.py` exists and was measured (E-02); not wired into the CDR (KI-04) |
| SF-10 | **PARTIALLY IMPLEMENTED** | E-01 measured Docling against pdfplumber (accuracy proxies, time, memory, GPU). Not measured: raw-text-to-LLM extraction, or Docling plus LLM, against labels |
| SF-11 | **ALREADY COVERED** for evidence retrieval; **CONFLICT** if read as retrieval-based extraction | ADR-010 plus E-05: top-20 retrieval reaches only 56% of obligation sentences. No embedding code; E-06 not run |
| SF-12 | **ALREADY COVERED**; **NEEDS CLARIFICATION** on hosting model | One codebase; `organization.settings`; RLS. ADR-014 is one organisation per deployment |
| SF-13 | **PARTIALLY COVERED** (FR-22 affected items, FR-24 conflicts); pattern registry **FUTURE ENHANCEMENT** (FR-46, FR-47 are R3); **NEEDS CLARIFICATION** on "pattern" | No diff code |

### Conflicts and the smallest adjustment proposed

| ID | Conflict | Smallest adjustment |
|---|---|---|
| C-1 | SF-09 defers OCR; FR-23 "OCR and No-Text Page Routing" is an R1 Must | Keep FR-23 in R1 but move it late (P8 or after P4). Meanwhile, P3-01 reports every no-text page explicitly (flag `no_text_layer`, listed in `coverage.failed_pages`), which already satisfies FR-02. Changing FR-23 to Should needs a stakeholder decision (Q1) |
| C-2 | SF-11 reads as retrieval-driven extraction; ADR-010 and E-05 show retrieval misses most requirements | Use SF-11's pipeline for **evidence retrieval and targeted questions** (SF-01, SF-04). Keep exhaustive section-aware windows for **requirement extraction**. SF-11 itself asks for this; no requirement change needed |
| C-3 | SF-08 remote AI versus "I want this process happening locally" (R2 13:39) and NFR-16 | No conflict if remote stays optional and off by default, as already designed. It does answer O-08 in part: record the decision with evidence |
| C-4 | My proposed order put go/no-go (P6a) before compliance (P5); SF-04 needs company evidence to estimate marks | Revise: build the company repository and retrieval (P5a) before go/no-go (see E) |

## D. Impact

**Does not change:**
- architecture (hub, workers, contracts, RLS);
- PostgreSQL as the only database;
- the exhaustive extraction design;
- the P0-P2 code;
- all existing requirement IDs.

**Must change**, each change small and additive:

| Area | Change | Migration | API | Tests |
|---|---|---|---|---|
| Documents | A document scope (`tender` or `company`) and owner columns, as Doc 06 already designed; company-level upload | Yes, 1 additive migration | `POST /company/documents` (openapi already lists `/company/evidence`) | New upload and isolation tests; existing tests unchanged |
| Evidence index | `evidence_chunk` with vector, tsvector, index version, active flag; invalidate on supersede | Yes | Search endpoint for review UI | Retrieval benchmarks B-04; invalidation test |
| Company facts | `company_evidence`; financial records and verifications (SF-05) | Yes | Import Excel; list and approve verifications | Golden tests with a synthetic workbook |
| Scoring | Structured criteria and score estimates with statuses | Yes | Read and approve estimates | Golden tests: RFP p.35 example; criteria table pp.21-26 |
| Pre-bid | Query and answer records linked to requirements | Yes | CRUD under the tender | Lifecycle tests |
| Collaboration | `task`, `task_item` (designed), tender members, comments; enforce `If-Match` | Yes | `/tasks` (in openapi) | Concurrency (409/428) tests |
| Versions and changes | Change records between document versions, categorised by attribute key | Yes | List changes | Diff golden test (needs an addendum sample) |
| AI providers | Second adapter behind `LLMAdapter`; settings flag; keys only on the worker host; audit every remote call | No (settings in jsonb) | Admin setting | Adapter contract test; "remote disabled" test |
| Contracts | New schemas for company evidence, score estimate, financial verification, pre-bid query and document change, as contract 1.2.0 | No | Yes | Valid and invalid examples per schema |
| Requirements | New FRs for SF-02, SF-04 (extend FR-29 or new), SF-05, SF-13 diff; IDs appended, never renumbered | No | No | RTM and test catalogue rebuilt |

## E. Updated roadmap (P0 to P2 unchanged)

Mandatory items are marked **M**, optional **O**, deferred **D**.

| Phase | Original objective (kept) | Feedback integrated | New or changed tasks |
|---|---|---|---|
| P0 to P2 | Done as audited | SF-07 verified | No reopening. P3-00 (git) is still outstanding |
| **P3** Vertical slice (M1) | Upload to reviewed field | SF-09 (text first), SF-10 (timing captured) | P3-01 drops OCR wiring and reports no-text pages explicitly (**M**). B-01 parser timing on the real worker (**M**). Rest of P3 as planned |
| **P4** Full intelligence (M2) | All categories, conflicts, checklist | SF-11 (exhaustive kept), SF-10 (B-02, B-03), SF-04 extraction of scoring criteria with structured rules (**M**), SF-13 version diff with change categories (**M**, as part of FR-22), SF-08 provider interface plus one remote adapter behind the off-by-default flag (**O**) | Scoring-criteria extractor; diff and change records |
| **P5a** Company repository (new split of P5) | Company and product evidence | SF-01, SF-06, SF-05, SF-11 retrieval (B-04: E-06 and E-07 run here, resolving INT-03 option b) (**M**) | Company upload and scope; chunk, embed, index, invalidate; evidence library UI; Excel turnover import and verification |
| **P6a** Decision (go/no-go) | State machine, go/no-go | SF-04 estimated marks, threshold, missing-evidence requests, bid viability summary (**M**) | Deterministic score engine; brief shows verified, provisional, missing and approved marks |
| **P5b** Compliance (M3) | Requirement-to-evidence compliance | SF-01 used for compliance; SF-02 pre-bid records and reassessment (**M** if stakeholder confirms Q7, else **O**) | Compliance engine, table UI, export |
| **P6b** Team workflow | Tasks, roles, retention | SF-03 multi-Pre-Sales assignment, tender members, comments, `If-Match` concurrency, final reviewer (**M**) | Uses the designed task model |
| **P7** Improvement (M4) | Feedback, packs | SF-13 pattern registry as a pack extension over verified change records (**D** to R3 unless Q6 says otherwise) | |
| **P8** Hardening | Security, recovery, UAT | SF-09 OCR wiring for FR-23 (**M** unless downgraded), SF-08 hardening (key handling, data-leak tests) (**O**), SF-12 configuration screens (**M** minimal) | |
| Deferred | | Advanced OCR; additional remote providers; pattern analytics over 30+ tenders (FR-47); pre-bid drafts (FR-35, R2) | |

### Effort impact (single developer, focused days)

| Item | Added days | Note |
|---|---|---|
| SF-01, SF-06 repository and index | +4 | P5 already budgeted retrieval; adds company scope, reuse, invalidation |
| SF-04 estimated marks | +6 | Rule types (slab, range, cap, cumulative), statuses, missing-evidence flow |
| SF-05 turnover verification | +5 | Excel import, figure extraction, unit and year normalisation, approvals |
| SF-02 pre-bid records | +4 | Records, links, reassessment flags |
| SF-03 collaboration extras | +3 | Members, comments, concurrency |
| SF-13 version diff | +3 | Pattern registry deferred |
| SF-08 provider interface and one remote adapter | +3 | Optional |
| SF-10, SF-11 benchmarks | +4 | B-01 to B-05 |
| SF-09 OCR moved later | -1 | Less rework now; total OCR work unchanged |
| **Net** | **about +31** | Previous estimate 92.5 days, so **about 124 focused days** before contingency |

That is roughly 6 months full time, or about 11 months at 20 hours a week. The R1-lite option in `docs/SINGLE_DEVELOPER_PLAN.md` grows to about 12 weeks full time if it includes the company repository and estimated marks (P3, P4, P5a, P6a).

## F. Technical investigation plan

No result below exists yet. Each benchmark records hardware, versions and configuration, keeps raw output, and uses the same documents for every candidate.

| ID | Question | Candidates | Data and ground truth | Measures | When |
|---|---|---|---|---|---|
| B-01 | Parser time and cost inside the real worker | Docling (GPU, CPU), pdfplumber, Docling plus coverage guard | GEM-BOB, RFP-BOB, PREBID-BOB (existing hashes) | Parse time per page and total, CPU, RAM, GPU memory, pages flagged | P3-01 |
| B-02 | Does structured parsing help extraction? | (a) pdfplumber text to Gemma; (b) Docling structured text to Gemma; (c) Docling with tables passed as tables | Human labels for RFP pp. 21-33 and 76-80 (T-005) | Precision, recall, F1, mandatory recall; marks extraction; time split into parse and LLM | P4 start |
| B-03 | Exhaustive versus retrieval for extraction (E-05 part 2) | Exhaustive windows; retrieval top-k with BM25, vectors, hybrid | Same labels | Recall per category; time | P4 |
| B-04 | Evidence retrieval quality (E-06, E-07) | BM25 / PostgreSQL FTS, EmbeddingGemma 2, BGE-M3, hybrid with RRF, with and without reranker; chunk 500/1,000/1,500 characters, overlap 0/15% | Company and product documents (O-05) or public datasheets; labelled requirement-to-passage pairs; exact part numbers | Recall@10, MRR, embedding time per page, query latency, index size | P5a start |
| B-05 | Local versus optional remote model | Gemma 4 E4B (local) versus one remote provider chosen by the stakeholder | Same labels; **only documents cleared for remote use** | Quality, latency, tokens, cost per tender (NFR-04), failure rate | P4, if SF-08 approved |
| B-06 | Estimated scoring correctness | Deterministic engine on extracted rules | RFP p.35 worked example (83.3, 92.2, 97.3); criteria table pp.21-26 labelled by hand; synthetic company evidence | Exact match of marks; correct status per criterion | P6a |
| B-07 | Turnover verification accuracy | Excel import plus document figure extraction plus deterministic comparison | Synthetic workbook and statements with planted mismatches, units (lakh, crore), year labels, standalone versus consolidated | Detection rate of planted mismatches; false matches (target 0); time saved versus manual | P5a |

**SF-10 clarification:** Docling and Gemma do different jobs. Docling turns a PDF into structured text, tables and positions; it does not decide what a requirement is. Gemma interprets text; it cannot see page positions or table geometry unless a parser supplies them, and it cannot read a PDF on its own. The meaningful comparison is therefore B-02: which parser output gives the language model the best input, at what time cost.

## G. Data model proposal (for review; no migration written)

All new tables carry `organization_id` with RLS, as every existing table does.

| Need | Proposed entity | Key fields | Notes |
|---|---|---|---|
| Company and tender repositories (SF-06) | Extend `document` | `scope` (`tender`, `company`), `owner_type`, `owner_id`, `category` (profile, financial, oem_authorisation, catalogue, datasheet, certification, past_project, reference, policy, other), `valid_from`, `valid_to` | Restores the Doc 06 owner columns; one physical file per hash, so no duplication |
| Company facts (SF-01) | `company_evidence` (Doc 06) | `kind`, `title`, `fact jsonb`, `document_version_id`, validity, `verification_status`, `verified_by` | Only human-verified facts are marked verified |
| OEM and products | `oem`, `product` (Doc 06), plus `product_document` link | | Authorisation letters are company evidence of kind `oem_authorisation` |
| Embeddings (SF-01, SF-11) | `evidence_chunk` (Doc 06) | `document_version_id`, page, block IDs, text, `tsv`, `embedding vector(n)`, `index_version`, `active` | Superseding a version sets `active=false`; a new model means a new `index_version` |
| Pre-bid (SF-02) | `prebid_item`, `prebid_item_requirement` | `kind` (bidder_question, official_clarification, corrigendum_reference), question, response, source version and page, status | Only `corrigendum_reference` items linked to a new document version change requirements |
| Collaboration (SF-03) | `task`, `task_item` (Doc 06); `tender_member`; `comment` | member role on tender; comment append-only | `If-Match` on `row_version` for updates |
| Scoring (SF-04) | `scoring_criterion`, `score_estimate`; `tender.qualifying_threshold` | criterion number, max marks, `rule jsonb` (slab, range, cumulative, cap, binary, exclusions), threshold source (RFP page or user-set); estimate marks, status (verified, provisional, missing_evidence, human_approved), calculation trace, evidence refs, run | Arithmetic in code; AI only proposes the rule structure, which a human approves |
| Financial verification (SF-05) | `financial_record`, `financial_verification` | year, metric, basis (standalone or consolidated), value numeric(18,2), unit, source (excel or document) with cell or page ref; status (match, mismatch, insufficient_evidence, missing_document, manual_review, human_approved), approver | The original workbook stays an immutable document version |
| Version changes (SF-13) | `document_change` | from and to version, change type (added, removed, modified), attribute key, before and after quotes with refs, pattern category, affected requirements, review status | Category reuses the reconciliation attribute keys |
| Pattern registry (SF-13, later) | `pattern` and `pattern_occurrence`, or a pack section | definition, category, occurrences, company mapping, verification | Decide in P7 between a table and a pack extension; no separate database |
| AI providers (SF-08) | `organization.settings` | `allow_remote_llm`, provider and model per task; **no keys** | Keys stay in the worker host environment; never in the database, browser, logs or git |

## H. Risks and questions for the stakeholder

| # | Question | Why it matters |
|---|---|---|
| Q1 | May FR-23 (OCR) move from R1 Must to later, or stay R1 but last? | Conflict C-1 |
| Q2 | Remote AI (SF-08): which tasks may use it? Are tender documents and company financials allowed to leave the premises? Who supplies keys? Which provider to validate first? | Data confidentiality; O-08 |
| Q3 | SF-12: one deployment per company (current ADR-014), or one hosted instance serving many companies? | Tenancy, security, operations |
| Q4 | SF-04: is the qualifying threshold always stated in the RFP? How should subjective criteria (presentations, demos) be estimated: excluded, or entered by a person? | Score validity |
| Q5 | SF-05: can you share a sample turnover workbook and the documents used as proof (audited statements, CA certificate)? Standalone or consolidated figures? Who approves? | Design of import and verification |
| Q6 | SF-13: is a "pattern" a type of change between versions, or a requirement that recurs across many tenders? How many past tenders exist to learn from? | Scope: diff is small; cross-tender analytics needs a corpus |
| Q7 | SF-02: are official clarifications binding by themselves, or only when issued as a corrigendum? Does it vary by buyer? | Whether answers may change requirements |
| Q8 | SF-03: is the final technical reviewer a Manager, or a new "Pre-Sales lead" role? | Role matrix (FR-19) |
| Q9 | SF-01: who may add documents to the company repository? How are expiring certificates handled? | Permissions; stale evidence |
| Q10 | Can you provide company documents, product datasheets and OEM letters (O-05)? | B-04, B-06, B-07 cannot run on real data without them |

**Risks:** scope grows by about a third for one developer (D); three features (SF-04, SF-05, SF-01) depend on company documents that do not exist yet; remote AI introduces a data-leak path (Doc 09 TH-07) that must be audited and testable as "off".

## I. Immediate next task

**P3-01, revised: real parse worker for text-based PDFs.**

**Why it comes first:**
- Every feedback item depends on documents being parsed for real. That covers tenders (SF-10, SF-11, SF-04 scoring extraction, SF-13 diff) and company documents (SF-01, SF-05).
- The mock worker hides real behaviour.
- It is the measured starting point for B-01.
- SF-09 makes it smaller: no OCR wiring now.

**Depends on:**
- worker runtime (T-104, tested);
- hub job service and worker API (T-306, tested);
- Docling and pdfplumber adapters and the CDR normaliser (T-102, T-105);
- contract addition CR-15 (worker download);
- P3-00 (git) remains strongly recommended first.

**Files:**
- `contracts/openapi.yaml`, `contracts/VERSIONING.md`;
- `apps/api/tip_api/routers/worker.py` with tests;
- new `intelligence/docintel/pipeline.py`;
- new `intelligence/worker/__main__.py`;
- `intelligence/worker/hub_http.py`;
- new unit tests;
- `fixtures/pdf/` synthetic files;
- the continuity files.

**Acceptance and testing** are in `NEXT_TASK.md`. In summary:
- GEM-BOB, RFP-BOB and PREBID-BOB produce stored, schema-valid CDRs through the web app;
- the coverage guard restores RFP pp. 4, 5, 6, 70 and 80;
- GEM-SIDBI's 7 pages are reported as `no_text_layer`, never silently empty;
- download is restricted to the current lease;
- a killed worker resumes;
- parse timings are recorded for B-01;
- all existing suites pass.
