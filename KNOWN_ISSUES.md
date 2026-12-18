# KNOWN ISSUES

Last updated: 3 December 2026.

Severity: **High** blocks the next milestone or risks data; **Medium** must be fixed before R1; **Low** is cosmetic or can wait.

## Bugs and gaps in the code

| ID | Severity | Issue | Where | Planned fix |
|---|---|---|---|---|
| KI-01 | Fixed | Workers could not download document bytes (CR-15) | Fixed 10 Nov 2026: lease-bound endpoint, contract 1.1.0, D-001 | Done |
| KI-02 | High | Requirements are found by rules (D-004) and, when a document is checked with the model, by Gemma 4 E4B (D-005). **No accuracy is measured** for either: E-04 needs your RFP labels | `docintel/obligations.py`, `aiengine/extract.py` | E-04 (your labels) |
| KI-03 | Fixed | Docling silently dropped body text on some pages | Fixed 10 Nov 2026: coverage guard; RFP pp. 4, 5, 6, 70, 80 now at recall 1.0 | Done |
| KI-04 | Medium | OCR is built but **dormant** (D-009, switched off 29 Nov 2026 at the stakeholder's word). Pages with no text layer are reported as not read. With `TIP_OCR=1`: about 30 s a page (OCR on the CPU), Hindi not read, a table cell can be lost, accuracy on scans not measured | `docintel/pipeline.py`, `adapters/docling_adapter.py` | When the stakeholder needs scanned tenders |
| KI-05 | Low | Real items now carry real boxes (17/17 on their text for GEM-BOB). The contract examples still carry illustrative boxes (CR-12), seen only in mock mode | `contracts/examples/` | P3-06 |
| KI-06 | Fixed | GeM regex missed values printed apart from their labels | Fixed 15 Nov 2026: `docintel/gem_fields.py` pairs by table position; bid opening and validity now found | Done |
| KI-07 | Medium | Only 3 of 9 roles have allow and deny API tests (FR-19) | `apps/api/tests/` | P6 |
| KI-08 | Medium | The heartbeat payload has no attempt number, so a stale worker's heartbeat cannot be told apart (CR-10) | `routers/worker.py` | P3-06 |
| KI-09 | Fixed | Finished jobs showed their last heartbeat stage | Fixed 10 Nov 2026: stage `done` or `failed` on completion | Done |
| KI-11 | Fixed | The pipeline reads the text layer twice (triage and guard); on the RFP that costs about as much as Docling itself (B-01) | Fixed 30 Nov 2026 (D-010): the text layer is read once per file and reused | Done |
| KI-12 | Fixed | Docling models are reloaded for every job | Fixed 30 Nov 2026 (D-010): one Docling adapter per worker process | Done |
| KI-13 | Low | First-job and fresh-worker Docling times vary (143 s for 7 pages; 92 s against 173 s for the RFP), cause unknown | B-01 | Repeat runs |
| KI-15 | Low | Fields found in text blocks (bid number, dated, EMD, ePBG) highlight the whole block, a line or two more than the value | `docintel/gem_fields.py` | When word-level boxes are kept in the CDR |
| KI-16 | Fixed | GeM fields and rules ran inside the parse job because workers could not read a stored CDR | Fixed 18 Nov 2026 (D-005): `GET /worker/document-versions/{id}/canonical`; the model pass runs as its own `extract_requirements` job | Done |
| KI-17 | Fixed | Review decisions were lost on re-parse | Fixed 15 Nov 2026: approved and corrected decisions carry over when attribute and quote match; others return to pending | Done |
| KI-18 | Low | Rejected items are not carried over on re-parse; they return to pending and must be rejected again | `routers/review.py::carry_over` | Decide in P4 with real RFP volumes |
| KI-19 | Low | Requirements and (since 25 Nov 2026, D-006) conflicts can be reviewed; tables and `add_missing` still return 422 | `routers/review.py` | P4 |
| KI-20 | Fixed | The upload button had not been clicked in a test | Fixed 17 Nov 2026: the Playwright M1 journey clicks it | Done |
| KI-22 | Fixed | A job failed because the worker's work folder had vanished after start-up (seen 17 Nov 2026; cause outside the worker) | Fixed: the folder is re-created at the start of every job, with a regression test | Done |
| KI-21 | Low | Every item from a garbled-text-layer page starts at low confidence and "needs review", so the progress count starts at 0 of 18 | `docintel/gem_fields.py` | Expected; revisit with real reviewer feedback |
| KI-14 | Low | The mock worker and the real worker both take `parse_document` jobs, so only one should run | `deploy/compose.yaml` profile `mock` | Mock is for UI tests only |
| KI-23 | Medium | The document outline takes heading levels from numbering (1, 1.1, Annexure, Section), because Docling marks every heading as one level. Unnumbered or oddly numbered headings can land at the wrong level | `docintel/sections.py` | Check against more tenders (KR-06) |
| KI-24 | Medium | Requirement categories come from heading words, deepest heading first. They are a sorting aid, not a measured classification; about 7% fall in "other" | `docintel/obligations.py::categorize` | Measure with E-04 labels; replace with the model pass if worse |
| KI-25 | Low | Table A gives 88 of its 90 rows: 2 rows fail the quote check even inside their own cell box and are dropped (counted in the job metrics) | `docintel/obligations.py` | P4-01 |
| KI-26 | Low | Items stored before 17 Nov 2026 keep their old categories until the document is read again (queue a `parse_document` job) | stored data | As needed |
| KI-27 | Fixed | The model marked 343 RFP items as "may reject the bid"; 21 had words saying so | Fixed 25 Nov 2026: only an item whose own text says rejected or disqualified is marked, for rules and model alike; stored items corrected once with the same rule (330 rows) | Done |
| KI-28 | Medium | The model pass takes about 30 s a window. Partly fixed 30 Nov 2026 (D-010): contents and cover windows are skipped; not re-measured | `aiengine/extract.py` | Shorter output schema; re-measure |
| KI-29 | Low | Re-reading a document (`parse_document`) replaces its merged list with rules only; the model pass must be run again | hub supersede rule (D-005) | Re-run the model job with `TIP_ANSWER_CACHE` set: cached windows take seconds (D-007) |
| KI-30 | Fixed | The rule splitter cut sentences after "Rs.", "No." and similar ("turnover of Rs.") | Fixed 18 Nov 2026: abbreviations never end a sentence; test added | Done |
| KI-31 | Fixed | 27 of 102 RFP windows lost their answers: the model's list was cut off at the 3,072-token output limit and was not valid JSON | Fixed 20 Nov 2026: a cut-off window is asked again in halves (up to 2 levels); counted as `split_windows` | Done |
| KI-32 | Fixed | About half of the model's thresholds are dropped because their numbers are not in the quote (299 dropped, 352 kept on the RFP), for example "three years" given as 3 | Fixed 30 Nov 2026 (D-010): number words count in the threshold check; needs re-measuring on the RFP | Done |
| KI-33 | Medium | The conflict check compares 9 facts the GeM bid states in fixed fields (turnover, MSE/startup relaxation, experience, EMD, validity, ePBG, closing and opening). Other disagreements (scope, SLA, payment terms) are not detected | `docintel/reconcile.py` | Model-assisted comparison, later in P4 |
| KI-34 | Fixed | Which document wins when a corrigendum changes a value is not decided; conflicts are shown and the reviewer decides | Decided 30 Nov 2026 (D-010): amendments are shown beside the items they touch and acknowledged by a person; nothing is applied automatically | Done |
| KI-35 | Low | The pre-bid meeting date is not filled in automatically (it is in the RFP's dates table, not a GeM field) | `routers/worker.py::_fill_dates` | With P4-03 |
| KI-36 | Low | The real tender's dates were filled once by a direct database update on 25 Nov 2026, so that change is not in the audit trail; new tenders get them through the audited job path | data | Done |
| KI-37 | Medium | 237 model-only items with no obligation word, in the item or its lead-in, are hidden by default. Some are real (staff qualification lists, payment milestones); the E-04 labels will tell how many | `RequirementList.tsx::isSecondary` | E-04 |
| KI-38 | Low | The checklist reads tables only. A document required only in running text is missed (for example "Commercial Bid should be strictly as per Annexure 15", RFP p. 73) | `docintel/checklist.py` | P4-04 or later |
| KI-39 | Low | A table cell can start with a word from the row above (eligibility proof C2 begins "number Undertaking…"). This is a parse artefact, shown as found | parse (Docling) | With table continuation work (T-107) |
| KI-40 | Low | The checklist owner is free text, not a user account | D-007 | With the task tracker |
| KI-41 | Low | The model answer cache (`TIP_ANSWER_CACHE`) holds quotes from tender text. It is off by default; delete the folder after use | `aiengine/extract.py::AnswerCache` | By design |
| KI-10 | Low | The web bundle is over 500 kB, because of pdf.js | `apps/web` build | P8 (code splitting) |

## Process and environment risks

| ID | Severity | Risk | Mitigation |
|---|---|---|---|
| KR-01 | High | **There is no git repository.** With one person on several devices, work can be lost or diverge | P3-00: create the repository and push it to a private remote before writing more code |
| KR-02 | High | One developer is working against a plan written for four people over 13 weeks | The re-plan is in `docs/SINGLE_DEVELOPER_PLAN.md`; agree the R1 cut with the stakeholder (O-02) |
| KR-03 | High | There is no human-labelled ground truth, so no accuracy claim is possible (E-04, FR-04, FR-23) | Budget labelling time in every phase. The developer labels; AI never does |
| KR-04 | Medium | Docker Desktop does not start at boot, so every service is down after a restart | Start Docker first; documented in PROJECT_CONTEXT.md |
| KR-05 | Medium | The GPU worker can only run on the HP Victus laptop (RTX 4050). No other device is measured | Do worker work on that machine. UI work can be done anywhere, using the mock |
| KR-06 | Medium | All evidence comes from one buyer (Bank of Baroda) plus one SIDBI GeM bid | Collect public tenders of other types during P4 (A-04, O-09) |
| KR-07 | Closed | Contract v1 frozen at 1.3.0 (D-003); deferred findings CR-3, 4, 6, 8, 10 revisit at P4 | Done |
| KR-08 | Medium | 35-58% of model quotes fail the verbatim check, and temperature 0 is not reproducible | The validation chain drops failed quotes; E-04 measures the recall cost |
| KR-09 | Low | Ollama still holds `llama3:8b-instruct-q4_0` (excluded by licence) and `gemma2:2b` | Never use them in benchmarks or demos; remove them when convenient |
| KR-11 | High | Stakeholder feedback adds about 31 focused days (124 total before contingency) for one developer | Agree priorities and the R1 cut with the stakeholder; see `docs/STAKEHOLDER_FEEDBACK_INTEGRATION.md` |
| KR-12 | High | SF-01, SF-04 and SF-05 need company documents, datasheets and a turnover workbook that nobody has supplied (O-05, Q5, Q10) | Request them now; use synthetic data for tests only |
| KR-13 | Medium | Optional remote AI creates a data-leak path (Doc 09 TH-07) | Off by default, keys only on the worker host, audit every remote call, a test that proves "off" works |
| KR-10 | Low | The migration role is a PostgreSQL superuser; there is no TLS and no login rate limit | P8 hardening |

## Unresolved questions

- **Stakeholder feedback questions:** Q1 to Q10 in `docs/STAKEHOLDER_FEEDBACK_INTEGRATION.md` section H. The most urgent are Q1 (is OCR still R1?), Q2 (what may go to remote AI?) and Q3 (one deployment per company or a hosted instance?).

- **Stakeholder questions:** O-01 to O-16 (`registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md`).
- **Internal decisions and contract findings:** INT-01 to INT-05 and CR-1 to CR-15 (`docs/OPEN_DECISIONS.md`, `docs/CONTRACTS_PLAN.md`).
- **Most important for scope:** O-02 (is the R1 scope right?) and O-13 (how many hours a week are available?).

## Added with P4-04 to P8 (30 Nov to 3 Dec 2026)

| ID | Severity | Issue | Where | Planned fix |
|---|---|---|---|---|
| KI-42 | High | Corrigendum reading, compliance mapping and eligibility rules are tested on synthetic documents only. No real corrigendum, datasheet or company document is available, so their accuracy is unknown | `docintel/corrigendum.py`, `docintel/compliance.py`, `tip_api/eligibility.py` | Run on real documents (O-05) and label results |
| KI-43 | Medium | Compliance retrieval is lexical (PostgreSQL full text): a paraphrase with no shared word ("SSO" against "single sign-on") is not found and shows "No evidence" | `tip_api/library.py` | Embeddings (pgvector) after E-06, E-07 |
| KI-44 | Medium | The pack gate runs the rule extractor only; a pack that changes the model passes the gate on rules alone | `routers/improve.py`, D-014 | Measure model changes with E-04 before activating |
| KI-45 | Low | Compliance response codes are C, PC, NC; tenders with their own scheme need a mapping at export | `tip_api/exports.py` | Per-tender response scheme |
| KI-46 | Medium | Security review findings S-1 to S-7 (in-memory rate limit, worker tokens never expire, unencrypted backups, no MFA (now addressed by D-017), `tip_owner` superuser, no dependency scan, TLS untested on a LAN) | `docs/SECURITY_REVIEW_P8.md` | See the review |
| KI-47 | Low | Clicking a tender action while its page is still loading can be overwritten by the load (seen once in the browser test when archiving) | `pages/Workspace.tsx` | Ignore stale loads after a user action |
| KI-48 | Low | Each one-time-code start sends an SMS; limits are per challenge, so someone who knows the password can start many challenges | `routers/auth.py`, D-017 | A per-account SMS limit per hour |
| KI-49 | Medium | The fast lane's type rules and GeM fact patterns are tested on synthetic documents only | `docintel/fastlane.py` | Run on real GeM bids and RFPs; adjust the rules |
| KI-50 | Low | When AI is used for summaries, the first 8 pages of each document go to the chosen provider (Sarvam by default here). Compliance on company documents stays local unless switched on | D-016, SF-08 | Stakeholder decision O-08; turn off training and retention in the provider's dashboard |
| KI-51 | Medium (only when used) | The `fixed` sign-in code provider uses the same code for everyone every time, so two-step adds little. Chosen for a one-person prototype on a laptop | `sms.py`, D-017 addendum | Switch to a real SMS provider (or an authenticator app) before anyone else uses the server |
| KI-52 | Medium | Requirements come from fixed rules until someone runs the AI check; categories and strength are rule guesses. The trust card says so | D-018, `TrustCard` | Run "AI double-check" per document, then review |
| KI-53 | Medium | A laptop that sleeps stops the worker; `caffeinate` keeps it awake only while the worker runs and the lid is open on battery may still sleep | `worker/runtime.py` | Run the worker on a machine that stays on, or plug in |
| KI-54 | Low | Deleting a tender removes rows that are otherwise immutable (decisions, feedback, job results, transitions). Only the audit event remains | `delete_tender`, D-018 | Prefer archive; delete is for mistakes and tests |
