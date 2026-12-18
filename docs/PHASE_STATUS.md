# Phase Status and Gate 1 Report

| Field | Value |
|---|---|
| Phase | P0 Baseline (week 1) |
| Report date | 3 November 2026 |
| Prepared by | AI assistant for the team; to be reviewed by Jason (T-002 owner) and Mithun (T-001, T-003 owner) |
| **Gate 1 verdict** | **NOT PASSED. P0 outputs are prepared; the human reviews and inputs that the gate needs have not happened.** |
| Next phase | P1 and P2 are **not started**, and must not start until the team decides how to proceed |

## 1. Exit criteria

| Gate 1 criterion | Required | State | Evidence | Met? |
|---|---|---|---|---|
| Reviewed SRS | Stakeholder and team review of `02_FINAL_SRS_V1.md` | Document exists (version 1.0-draft); no review held | `docs/IMPLEMENTATION_BASELINE.md` pins its hash | **No** |
| Hardware inventory | All four machines measured | 1 of 4 (Darshan), measured 3 Nov 2026 | `docs/HARDWARE_INVENTORY.md` | **No** |
| Initial labels | Page-level ground truth started | 318 pages pre-labelled by a deterministic script; 0 human labels | `eval/labels/page_triage/v0.1/` | **Partly**: started, not verified |
| Repository rules | Standards, templates, CI agreed | Written and checked locally; not yet accepted by the team; no git repository yet | `docs/DEVELOPMENT_STANDARDS.md`, `.github/` | **Partly** |
| Contract review | Owners review contracts v1 | Technical pre-review with 8 findings; meeting not held | `docs/CONTRACTS_PLAN.md` | **No** |
| Stakeholder decisions O-01 to O-05 | Answered with evidence | Checklist ready; no answers | `docs/OPEN_DECISIONS.md` | **No** |

## 2. Task status

| Task | Owner | Done in P0 | Still needed to close |
|---|---|---|---|
| T-001 | Mithun | Darshan's machine measured; collection scripts for Windows, macOS, Linux; 5 findings (H-1 to H-5) | Jason, Mithun, Nahyan run `tools/collect_hardware.*`; GPU-in-Docker check on Darshan's machine |
| T-002 | Jason | 14-question checklist, 8 confirmed facts with citations, decision-record template | Hold the meeting; record each answer as `D-NNN` |
| T-003 | Mithun | Standards, branch and commit rules, PR, task and decision templates, CI workflow, `.gitignore`, `check_repo_rules.py` | Team accepts; `git init`; choose git host (O-14); protect `main` |
| T-004 | Mithun, Darshan, Nahyan | Ownership table, 13 valid and 6 invalid examples checked, 8 review findings (CR-1 to CR-8) | Review meeting; decision per finding; sign-off by both teams |
| T-005 | Nahyan, Darshan | Dataset structure, manifest with hashes, templates, annotation and adjudication rules, 4-week plan | Human labels; second labelling; tag 0.2.0; more tenders |
| T-006 | Darshan | Found that the RFP has text on every page; listed 114 unread pages and 16 hard pages, with reading priority | Read and label them |

## 3. Checks run on 3 November 2026

| Check | Result |
|---|---|
| `python tools/check_consistency.py` | PASS 2058, FAIL 0 (1960 before P0; new checks come from IDs cited in P0 files). Includes the nested copy |
| `python tools/check_repo_rules.py` | 0 failures (nested copy excluded, pending INT-01) |
| Generators rebuilt in a clean copy | No differences, so the CI "generated files up to date" step is reliable |
| `python tools/check_contract_examples.py` | 6 of 6 invalid examples rejected |
| Branch rule | `darshan/t-005-page-labels` accepted; `feature/foo` rejected |

## 4. Findings that change the plan

1. **T-006 was mis-described.** The RFP is not scanned; 114 of its pages were only keyword-scanned in Phase 2. The only image-only document is GEM-SIDBI. Requirement labels from those 114 pages are not yet trustworthy.
2. **Python 3.14 on Darshan's machine** conflicts with the 3.13 pin in Document 04 (H-2).
3. **GPU access from Docker is unverified** on the only GPU machine measured (H-3).
4. **Installed Ollama models are not on the shortlist**; one is a Llama model, which was rejected on licence grounds (H-4).
5. **Contract tests do not enforce formats** such as UUIDs (CR-1).
6. **A nested duplicate folder** with an outdated, misspelt work package still exists (INT-01).

## 5. Decisions needed before P1 and P2

| Decision | Who | Options |
|---|---|---|
| Hold the stakeholder meeting (T-002) | Jason | Date to be set |
| Accept the standards and create the repository | All, Mithun leads | Accept as written / amend |
| Hold the contract review and decide CR-1 to CR-8 | Mithun, Darshan, Nahyan | Per finding |
| Delete or keep the nested folder (INT-01) | Mithun | Delete after diff / keep as archive |
| Start P1 and P2 before Gate 1 closes? | All | Document 10 allows P1 and P2 to overlap P0; the team decides |

---

# P1 Feasibility and P2 Foundation status (3 November 2026)

P1 and P2 were run in parallel at the team's instruction, **while Gate 1 is still open**. Document 10 allows P1 and P2 to overlap P0, but nothing below is approved.

## P1 Feasibility (Gate 3)

| Task | Owner | State | Evidence |
|---|---|---|---|
| T-101 Page triage | Darshan | Built: per-page text source and quality flags | `intelligence/docintel/triage.py` |
| T-102 Parser adapter interface | Darshan | Built: Docling and pdfplumber adapters | `intelligence/docintel/adapters/` |
| T-103 E-01 parser benchmark | Darshan | **Run** | `experiments/reports/E-01.md` |
| T-104 Worker runtime, lease, checkpoint | Darshan | Built and tested (in-memory hub and real API) | `intelligence/worker/`, 4 + 1 tests |
| T-105 CDR normaliser | Darshan | Built: CDRs validate against contract v1 | `intelligence/docintel/cdr.py` |
| T-106 E-02 OCR benchmark and pipeline | Darshan | **Run**; criterion not met | `experiments/reports/E-02.md` |
| T-201 LLM client and adapters | Nahyan | Built: Ollama adapter with schema-constrained output | `intelligence/aiengine/llm.py` |
| T-202 Evaluation harness | Nahyan | Built and tested; **no gold labels to run on** | `eval/harness/metrics.py` |
| T-203 E-03 model benchmark | Nahyan | **Run** | `experiments/reports/E-03.md` |
| T-204 E-04, E-05 extraction benchmarks | Nahyan | E-04 **blocked**; E-05 part 1 run | `E-04.md`, `E-05.md` |
| T-205 Validation chain, metadata fallback | Nahyan | Built and tested; a test caught a 200-versus-2000 number bug, now fixed | `intelligence/aiengine/validate.py` |
| T-208 E-06, E-07 | Nahyan | **Not run, by schedule (weeks 6-8)** | `E-06_E-07.md`, INT-03 |

**Gate 3 verdict: NOT PASSED.** Measured feasibility results are available for review, but:

1. Accuracy (E-04) is unmeasured: no human labels (INT-04).
2. E-02 missed its criterion (6 of 7 key fields).
3. E-06 and E-07 are scheduled after P1. **The schedule conflict (INT-03) needs a documented decision before Gate 3 can be declared passed.** The schedule was not changed.
4. All evidence comes from one buyer's documents.

**Headline findings:** a 6 GB laptop can read a 214-page RFP fast enough. Docling parses it in 34 s on GPU, and Gemma 4 E4B projects to about 21 minutes. But Docling silently drops text on some pages, so a coverage guard is mandatory. Retrieval-only extraction reaches at most 56% of obligation sentences even at top-20. And 35-58% of model quotes fail a verbatim check.

## P2 Foundation (Gate 4)

| Task | Owner | State | Evidence |
|---|---|---|---|
| T-301 API scaffold, CI, Compose | Mithun | Built; runs in Docker | `apps/api/`, `deploy/compose.yaml`, `.github/workflows/ci.yml` |
| T-302 Identity, roles, RLS | Mithun | Built and tested, including database-level isolation | `docs/P2_FOUNDATION.md` section 3 |
| T-303 Tender and document services | Mithun | Built; versions immutable; uploads validated and deduplicated | Same |
| T-304 Audit service | Mithun | Built: append-only, hash-chained, tamper detected in test | Same |
| T-305 Mock worker, fixture results | Mithun | Built; processed a real upload in Docker | `tools/mock_worker/` |
| T-306 Job service and worker API | Mithun | Built: lease, heartbeat, checkpoint, idempotent results, retries | 7 worker tests |
| T-401 App shell, tender workspace | Jason | Built (sign-in, list, create, upload, jobs, requirements) | `apps/web/` |
| T-402 Evidence viewer | Jason | Built: pdf.js page plus highlight; **example coordinates are illustrative (CR-12)** | `EvidenceViewer.tsx`, 2 tests |
| T-403 Requirement review, bulk actions | Jason | **Not started**: depends on T-307 (weeks 4-5) | |

Tests on 3 Nov 2026: API 22 passed on real PostgreSQL; intelligence 10 passed; web 2 passed, plus typecheck and build. Consistency check: PASS 2107, FAIL 0. Repository rules: 0 failures. CI is defined but has never run, because there is no git host yet (O-14).

## M0 exit (week 3)

| M0 criterion | State | Met? |
|---|---|---|
| Contract v1 frozen | Not frozen; 14 findings (CR-1 to CR-14) await the team review | **No** |
| Mock flow works | Upload, then queued job, then mock worker, then validated result, then requirements and evidence viewer: worked in Docker on 3 Nov 2026 | **Yes** (locally) |
| Database and services running | PostgreSQL, API and mock worker in Docker Compose; web dev server | **Yes** (locally) |
| P1 results available for review | E-01, E-02, E-03, E-05 part 1 reports | **Yes**, partly (E-04, E-06, E-07 missing) |
| Gate 3 and Gate 4 review complete | Not held | **No** |

**M0 is not reached.** The decisions needed are INT-03, INT-04, the contract review (CR-1 to CR-14, then freeze), and a git host (O-14) so CI can run. Work stops here; full workflow (T-308) and compliance (T-209) are not started.
