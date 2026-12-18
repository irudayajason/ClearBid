# TASK STATUS

Last verified: 4 December 2026 for D-019 and contract 1.16.0 (hub 125/125, web 30/30 with typecheck, consistency 1911/1911, repository rules 0 failures, negative examples 14/14, browser check of the email-code screens in example-data mode). Before that, for D-018 and contract 1.15.1 (hub 118/118, intelligence 100 plus 1 skipped, web 30/30 with typecheck and build, consistency 1909/1909, repository rules 0 failures, negative examples 14/14, browser check in example-data mode, browser journeys 3 passed and 2 skipped on the live stack because the Bank of Baroda tender is not loaded). Before that, for D-016 and D-017 (hub 95/95, intelligence 96 plus 1 skipped, web 30/30 with typecheck and build, consistency 1894/1894, repository rules 0 failures, negative examples 14/14, browser check of the whole flow on the live stack with Sarvam). Earlier: 3 December 2026, by re-running every suite: hub 88/88 on PostgreSQL (also 88/88 as the non-superuser migration role on a fresh stack), intelligence 86 plus the opt-in offline Docling test, web 30/30 with typecheck and production build, browser journeys 5/5 (M1, dashboard, 3 new), consistency 1865/1865, repository rules 0 failures, negative contract examples 13/13, backup restored into a second stack with identical counts.

Statuses: **Complete and tested**, **Implemented but untested**, **Partially implemented**, **Not implemented**, **Blocked**, **Unable to verify**. "Done" means its acceptance criteria were demonstrated, not that code exists.

## P0 Baseline (Gate 1: NOT PASSED)

| Task | Expected | Status | Evidence | Gap |
|---|---|---|---|---|
| T-001 Hardware inventory | All machines measured | Partially implemented | `docs/HARDWARE_INVENTORY.md`: only the HP Victus (RTX 4050 6 GB) measured | Measure every device you now develop on (`tools/collect_hardware.*`) |
| T-002 Stakeholder decisions | Answers to O-01 to O-05 etc. with evidence | Blocked | `docs/OPEN_DECISIONS.md` checklist, template | Meeting not held; no answers |
| T-003 Repository and standards | Repo, branch rules, CI | Partially implemented | `docs/DEVELOPMENT_STANDARDS.md`, `.github/`, `tools/check_repo_rules.py` | **No git repository**; CI has never run |
| T-004 Contracts v1 | Reviewed, examples, versioning | Complete and tested | All 16 findings decided; **frozen at 1.3.0** (D-003); 13 valid + 8 invalid examples with format checks | Deferred findings CR-3, 4, 6, 8, 10 to revisit |
| T-005 Ground truth | Versioned dataset, labels started | Partially implemented | `eval/manifest.yaml`, 318-page machine pre-labels | **0 human labels** |
| T-006 Unread RFP pages | 114 pages read and labelled | Partially implemented | `eval/labels/page_triage/v0.1/rfp_page_map.csv` | Reading not done |

## P1 Feasibility (Gate 3: NOT PASSED)

| Task | Expected | Status | Evidence | Gap |
|---|---|---|---|---|
| T-101 Page triage | Text source per page | Complete and tested | Exercised by `intelligence/tests/test_pipeline.py` and the P3-01 acceptance run | Reads the text layer separately from the guard (KI-11) |
| T-102 Parser adapter interface | Swappable parsers | Complete and tested | The pipeline takes any adapter; tests swap in a fake parser; Docling ran on all 4 samples in the worker | |
| T-103 E-01 parser benchmark | Parser decision | Partially implemented | `experiments/reports/E-01.md` | Granite-Docling not run; one tender only |
| T-104 Worker runtime | Lease, heartbeat, checkpoint | Complete and tested | Runtime tests; real parse worker `intelligence/worker/__main__.py`; kill test resumed at p. 76 | |
| T-105 CDR normaliser | Contract-valid CDR | Complete and tested | Pipeline tests validate CDRs against the schema; 4 real CDRs stored and valid; coverage guard built | OCR deferred (SF-09) |
| T-106 E-02 OCR | OCR choice, pipeline | Partially implemented | `experiments/reports/E-02.md`, `docintel/ocr.py` | Criterion missed (6/7 fields); Tesseract not run; OCR not wired into the CDR |
| T-201 LLM client | Local model adapter | Implemented but untested | `aiengine/llm.py`, used by E-03 | No unit tests |
| T-202 Evaluation harness | Metrics on labels | Complete and tested | `eval/harness/metrics.py`, unit tests | No gold data to run on |
| T-203 E-03 model benchmark | Model fits and speed | Complete and tested | `experiments/reports/E-03.md` | Small sample (4 windows) |
| T-204 E-04, E-05 | Accuracy; exhaustive vs RAG | Partially implemented | E-05 part 1 in `experiments/reports/E-05.md` | E-04 blocked on labels (INT-04) |
| T-205 Validation chain | Quote, number, cross-field checks; fallback | Partially implemented | `aiengine/validate.py`, used by the GeM extractor; tests caught a 200 vs 2000 bug and an unverified quote scoring above zero | Pydantic repair retry and cross-field rules arrive with the LLM in P4; the old regex fallback is superseded by `docintel/gem_fields.py` |
| T-208 E-06, E-07 | Retrieval choice | Blocked | `experiments/reports/E-06_E-07.md` | Scheduled weeks 6-8; INT-03 undecided |

## P2 Foundation (Gate 4: NOT PASSED; M0 not reached)

| Task | Expected | Status | Evidence | Gap |
|---|---|---|---|---|
| T-301 API scaffold, CI, Compose | Running hub | Partially implemented | `apps/api/`, `deploy/compose.yaml`, migrations up/down tested | CI never run; generated Pydantic types not added |
| T-302 Identity, roles, RLS | Login, permissions, isolation | Implemented but untested | Isolation and core permission tests pass | Only 3 of 9 roles have allow/deny tests (FR-19 needs all) |
| T-303 Tender and document services | Upload, versions, immutability | Complete and tested | `test_documents_and_audit.py` | Addendum impact listing (FR-22) belongs to P4 |
| T-304 Audit service | Append-only, hash chain | Complete and tested | Tamper test passes | No audit viewer UI |
| T-305 Mock worker | Contract-valid fixtures | Complete and tested | End-to-end test and Docker run | Fixture bbox is not on the real quote (CR-12) |
| T-306 Job service, worker API | Lease, retries, idempotent results | Complete and tested | 11 worker tests, including lease-bound download (CR-15, D-001) | |
| T-401 App shell, workspace | Sign-in, tenders, upload, status | Implemented but untested | Manual M1 run 15 Nov 2026; component tests cover the coverage line and review panel | No automated browser test yet (P3-05) |
| T-402 Evidence viewer | Page with highlight | Partially implemented | `EvidenceViewer.tsx`, 2 tests | Highlight never checked with real coordinates |
| T-403 Requirement review | Approve, correct, bulk | Partially implemented | Single-item review screen (P3-04), 6 component tests, M1 browser run | Bulk actions not built |

## P3 Vertical slice (current phase): target M1

| ID | Task | Maps to | Status |
|---|---|---|---|
| P3-00 | Version control and repository clean-up | T-003, INT-01, O-14 | Not implemented (needs your decision on a git host) |
| P3-01 | Real parse worker end to end (text PDFs; OCR deferred by SF-09) | T-104, T-105, CR-15 | **Complete and tested** (10 Nov 2026): all 10 acceptance criteria demonstrated; evidence in `IMPLEMENTATION_LOG.md` |
| P3-02 | GeM metadata extraction with verified quotes | T-108, T-205 | **Done except acceptance 2**, which is **blocked on your labels** (15 Nov 2026). Criteria 1, 3, 4 and 5 demonstrated; see `IMPLEMENTATION_LOG.md` |
| P3-03 | Review service: approve, correct, keep original, feedback, audit | T-307 (part) | **Complete and tested** (15 Nov 2026): all 5 criteria demonstrated; contract 1.2.0 (D-002); see `IMPLEMENTATION_LOG.md` |
| P3-04 | Review UI for one tender | T-403 (part) | **Complete and tested** (15 Nov 2026): all 6 criteria demonstrated in the browser and tests; see `IMPLEMENTATION_LOG.md` |
| P3-05 | Human labels for GEM-BOB and GEM-SIDBI metadata; M1 demo and browser test | T-005 (part), T-410 (part) | **Browser test and M1 record done** (17 Nov 2026): Playwright journey passed 3 times on the real worker and once on the mock; `docs/M1_SIGNOFF.md`. **Labels still waiting on you** |
| P3-06 | Contract decisions CR-1 to CR-16, freeze | T-004 | **Complete** (17 Nov 2026): D-003, contract frozen at 1.3.0 |

**P3 status (17 Nov 2026): every implementation task is done and M1 is demonstrated end to end (`docs/M1_SIGNOFF.md`). Two items remain yours: P3-00 (git) and the GEM-BOB labels (P3-02 criterion 2).**

## P4 Full tender intelligence (started 17 Nov 2026): target M2

| Task | What | Status |
|---|---|---|
| P4-00 | Document outline, rule-based requirement candidates, workspace redesign (D-004, contract 1.4.0) | **Done and tested** (17 Nov 2026): every uploaded document is split into sections (outline with pages) and its obligation sentences and numbered compliance rows become requirement candidates, each quote checked against the page; the workspace was redesigned around the page. Accuracy is **not measured** (needs your labels) |
| P4-01 | Local model pass (Gemma 4 E4B) over every section window, merged with the rules; worker read of a stored parse (D-005, contract 1.5.0) | **Built and run** (18-25 Nov 2026): RFP, GeM bid and pre-bid file processed; "Check with the model" in the workspace; results in `experiments/reports/P4-01.md`. **Accuracy (E-04) not measured: needs your RFP labels** |
| P4-02 | Conflicts between documents; portfolio dashboard and tender overview; archived tenders (D-006, contract 1.6.0) | **Done and tested** (25 Nov 2026): the M2 test case shows - GeM bid "no MSE / startup relaxation" against RFP p. 77 "MSE / Start-ups Rs. 7.50 Crores", both sources verified; 9 facts compared (5 agree, 2 differ, 2 not in the RFP). Demo script: `docs/DEMO_26_NOV_2026.md` |
| P4-03 | Requirement context (lead-ins), buyer terms, honest modality; bid checklist with status and owner; model answer cache (D-007, contract 1.7.0) | **Done and tested** (26 Nov 2026). On the BoB RFP: model-only items 750 → 284, model-only "mandatory" 722 → 10, 629 items carry their lead-in, 305 buyer terms and unconfirmed model suggestions hidden by default; checklist finds all 18 Annexure 01 documents (FR-31 acceptance), 12 eligibility proofs, EMD and ePBG. Report: `experiments/reports/P4-03.md`. Corrigendum handling moved to P4-04 |

Later phases (P4 to P8) are planned in `docs/SINGLE_DEVELOPER_PLAN.md`. Stakeholder feedback SF-01 to SF-13 is mapped onto them in `docs/STAKEHOLDER_FEEDBACK_INTEGRATION.md` section E (pending approval).

| P4-04 | Document versions and corrigenda; speed fixes (D-010, contract 1.9.0) | **Done and tested** (30 Nov 2026): a newer parsed version supersedes the old one's items and the difference is listed; corrigendum amendments (existing/amended tables, "read as" sentences, date extensions) are linked to the items they touch and acknowledged by a person, who can apply a date change (audited). KI-11, KI-12, KI-28, KI-32 fixed. **Not run on a real corrigendum: none available** |

**M2 still needs:** your RFP labels (E-04) and Table A at 90 rows (KI-25).

## P6a Decision workflow (built 30 Nov 2026)

| Task | Expected | Status | Evidence |
|---|---|---|---|
| T-308 Tender state machine | Document 07 section 4 with guards | **Done and tested** | `routers/workflow.py`, `test_workflow.py` (D-011, contract 1.10.0) |
| T-210 Eligibility rules (FR-27) | Exact turnover and age checks; data_not_found | **Done and tested** | `tip_api/eligibility.py`, `test_eligibility.py` (8 cases) |
| T-406 Go/no-go brief (FR-28) | Blockers, gaps, decision by a Manager | **Done and tested** | Critical conflicts block a go; unknown mandatory criteria need an override; snapshot stored |
| FR-26 records part | Company facts with validity | **Done and tested** | Company page; `/company/evidence` |
| T-405 Tracker (FR-18) | Deadlines and progress | **Done** | Dashboard shows tasks, overdue, checklist |

## P5 Compliance, M3 (built 30 Nov 2026)

| Task | Status | Evidence | Gap |
|---|---|---|---|
| Evidence library, indexing, search (FR-26, T-208) | **Done and tested** | `tip_api/library.py`, PostgreSQL full-text index | Embeddings not added (E-06, E-07) |
| Compliance engine (FR-14, FR-15, T-209) | **Done and tested** | `docintel/compliance.py`: numbers by code, model judge with verified quote; 200 CC never meets 2000 CC | **No real datasheets (O-05); accuracy not measured** |
| Compliance review, OEM confirmation (FR-16, FR-37) | **Done and tested** | `test_compliance_api.py` | |
| Scoring (FR-29) | **Done and tested** | RFP p.35 example gives 83.3, 92.2, 97.3 | |
| Compliance sheet and JSON export (FR-30, FR-40) | **Done and tested** | XLSX, DOCX with banned-phrase warnings; JSON validated against schemas | M3's 90-row sheet waits for KI-25 |

## P6b Team workflow (built 30 Nov 2026)

| Task | Status | Evidence |
|---|---|---|
| Tasks (FR-20) | **Done and tested** | One action assigns many items; Document 07 section 6 state machine (D-013) |
| User management (FR-19) | **Done and tested** | Administration page; role matrix: 19 permissions × 9 roles in `test_role_matrix.py`; refused actions audited |
| Retention (FR-21) | **Done and tested** | Closed tenders read-only and searchable; file deletion needs a Manager's request and another administrator's approval |

## P7 Improvement, M4 (built 30 Nov 2026)

| Task | Status | Evidence | Gap |
|---|---|---|---|
| Feedback triage | **Done and tested** | Improvement page; regression cases from corrections (D-014) | |
| Intelligence packs with gate and rollback (FR-45, T-212) | **Done and tested** | `test_improve.py`, `test_packs.py`, `test_evaluate_worker.py` | The gate covers the rules, not the model pass |

## P8 Hardening (built 30 Nov to 3 Dec 2026)

| Task | Status | Evidence | Gap |
|---|---|---|---|
| TLS front end, login rate limit, security headers | **Done**; rate limit and headers tested | `deploy/Caddyfile` (profile `lan`), `test_hardening.py` | TLS not tried on an office network |
| Non-superuser migration role | **Done and tested**, applied to the live database 3 Dec | `tip_migrator`; 88 tests pass as it | |
| Backup, restore, upgrade (NFR-12) | **Done and tested** on the live data in a second stack | `deploy/scripts/`, `docs/OPERATIONS.md` | |
| Offline test (E-08, NFR-16) | **Done and tested** | `intelligence/tests/test_offline.py` | |
| Clean-machine install | **Done and tested** on a second stack | `deploy/install.sh` | |
| Playwright journeys (T-410) | **Done and tested** | `apps/web/e2e/journeys.spec.ts` | |
| Security review | **Done** (self-review) | `docs/SECURITY_REVIEW_P8.md`: 7 open findings, none blocking a pilot | Not an independent test |
| Usability study (E-10), UAT (Gate 7) | **Not done: needs people** | Protocol ready: `docs/UAT_AND_USABILITY_PROTOCOL.md` | |
| Performance on the full package | **Partly**: parse and model times measured in P4 (D-008) | `experiments/reports/P4-01.md` | Not re-measured after the KI-11, KI-12 and KI-28 fixes |

## Fast lane, AI provider and sign-in (built 4 Dec 2026)

| Task | Status | Evidence | Gap |
|---|---|---|---|
| AI provider in the portal (D-016): Sarvam, Groq, Gemini, OpenAI-compatible or local Ollama; key encrypted, write-only | **Done and tested** | `routers/ai.py`, `secretbox.py`, `test_auth_ai_fastlane.py`; live test with Sarvam (329 ms) | Groq and Gemini not tried live |
| Fast lane (D-016): type detection, GeM facts with page, tender fields filled, one AI summary per document | **Done and tested**, browser check 4 Dec | `docintel/fastlane.py`, `routers/fastlane.py`; 2 synthetic PDFs: sorted and summarised in 1.3 to 2.1 s | Tried on synthetic PDFs only; needs real GeM bids |
| Parallel model windows and live progress ("window x of y") | **Done and tested** | `aiengine/extract.py`, `worker/runtime.py`; AI check of a 1-page RFP in 2.3 s through Sarvam | Not measured on the full BoB RFP |
| Step-by-step workspace (Steps tab) | **Done**, browser check 4 Dec | `components/GuidedPanel.tsx` | Usability not studied (E-10) |
| Interface redesign: palette, bubble menus, wizard, motion, less text on screen | **Done**, browser check 4 Dec (light, dark, phone) | `components/BubbleNav.tsx`, `components/motion.tsx`, `styles.css`, `e2e/ui.ts` | Playwright journeys not re-run (browser not installed); usability not studied (E-10) |
| Sign-up with email, Google sign-in, mobile one-time code (D-017) | **Done and tested** (email and code in the browser) | `routers/auth.py`, `pages/Login.tsx`, `TwoStepSetup.tsx` | Google needs OAuth credentials; real SMS needs Twilio or Fast2SMS (dev mode shows the code on screen) |

## Stakeholder feedback items (8 Nov 2026)

| ID | Classification | Planned phase |
|---|---|---|
| SF-01 Shared company, OEM and product repository with retrieval | Partially implemented (foundations only) | P5a |
| SF-02 Pre-bid queries and clarifications | New enhancement | P5b |
| SF-03 Multiple Pre-Sales users per tender | Already covered in design, not implemented | P6b |
| SF-04 Estimated marks and bid viability | Partially covered; new enhancement | P4 (extract), P6a (estimate) |
| SF-05 Turnover verification from Excel | New enhancement | P5a |
| SF-06 Company versus tender repositories | Partially implemented | P5a |
| SF-07 PostgreSQL mandatory | Already implemented | Done |
| SF-08 Optional external AI providers | Partially implemented (interface only) | P4 (optional), P8 |
| SF-09 OCR not an immediate priority | Conflict with FR-23 (Q1) | P8 |
| SF-10 Docling versus alternatives | Partially implemented (E-01) | P3 (B-01), P4 (B-02) |
| SF-11 Docling, embeddings, Gemma pipeline | Covered for retrieval; conflict if used for extraction | P4, P5a |
| SF-12 One configurable platform | Already covered; needs clarification (Q3) | P6, P8 |
| SF-13 RFP changes and patterns | Partially covered; registry future (R3) | P4 (diff), P7 or R3 |
