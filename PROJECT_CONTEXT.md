# PROJECT CONTEXT (read this first in every new conversation)

Last updated: 8 November 2026. Owner: the single implementation lead (one person, one AI coding account, several devices).

## 1. What we are building

A **local-first Tender Intelligence Platform** for an IT partner or distributor that bids on Indian government tenders (GeM and buyer portals). A bid team uploads a tender package (GeM bid PDF, RFP of 200+ pages, pre-bid replies, addenda). The system:

1. reads every page, using OCR where a page has no text;
2. extracts requirements (eligibility, EMD, scope, technical, commercial, documents, scoring), each with an exact quote and page location;
3. flags conflicts between documents (for example GeM says no MSE relaxation, the RFP gives Rs 7.50 Crore) and never picks a winner itself;
4. checks the company's and products' evidence against requirements ("compliance"), where missing proof means "insufficient evidence", never "compliant";
5. supports a human go/no-go decision, task tracking and export.

Humans review and approve everything critical. The system gives facts with sources.

## 1a. Stakeholder feedback of 8 November 2026 (SF-01 to SF-13)

Received after the design presentation; assessed in `docs/STAKEHOLDER_FEEDBACK_INTEGRATION.md`. **Not yet approved or merged into requirements.** Firm points:
- PostgreSQL is mandatory (SF-07; already true);
- OCR comes after the text-PDF baseline (SF-09);
- remote AI providers are optional only, never required (SF-08).

Pending approval:
- a shared company, OEM and product repository with retrieval (SF-01, SF-06);
- estimated marks against a threshold (SF-04);
- turnover verification from Excel (SF-05);
- pre-bid records (SF-02);
- multi-Pre-Sales work (SF-03);
- version-change patterns (SF-13).

The stakeholder questions Q1 to Q10 are in section H of that file.

## 2. Architecture (Document 03; ADR-001, ADR-002)

```text
Browser (React)  --HTTPS-->  Hub: FastAPI modular monolith + PostgreSQL 18/pgvector + file store   (Docker Compose)
                                    ^
                                    | /api/v1/worker/* (bearer token, pull model: lease, heartbeat, checkpoint, result)
GPU laptop: worker = docintel (Docling, pdfplumber, RapidOCR) + aiengine (Ollama local LLM)
```

- Workers never touch the database. If the worker is off, jobs wait in the queue.
- Every client table has Row-Level Security by organisation. The app role cannot bypass it.
- Shared JSON contracts in `contracts/` are the boundary between hub and worker: **frozen at 1.3.0** (D-003), now **1.6.0** (D-004: outline endpoint, hierarchical `section_path`, `obligation.*` attributes; D-005: worker read of a stored parse, `found_by`; D-006: conflicts, dashboard, archived tenders; D-007: checklist, lead-ins, 1.7.0; D-008: job timings, 1.8.0; D-010 versions and corrigenda, 1.9.0; D-011 decision workflow, 1.10.0; D-012 compliance, 1.11.0; D-013 team workflow, 1.12.0; D-014 packs, 1.13.0; D-015 hardening, contract **1.13.1**). Any change needs a decision record, a contract test and an example.
- **Status (3 Dec 2026):** every planned phase (P0 to P8) is built and tested. What remains needs people or real documents: see `NEXT_TASK.md`.

## 3. Fixed principles (never compromise)

Evidence or abstain. Unknown stays unknown ("not_stated", "insufficient_evidence"). AI never invents requirements, references or company evidence. Code, not AI, does numbers, dates and money. Humans decide; conflicts go to humans. Originals and versions are immutable. Only human-verified data becomes learning data. Organisations are isolated. Important actions are audited (hash-chained log).

## 4. Where things are

| Path | What |
|---|---|
| `01_`...`10_*.md` | Formal design documents (requirements in 02, roadmap in 10). Source of truth for scope |
| `data/` + `tools/build_*.py` | Sources for generated files (SRS, RTM, ADRs, contracts, work packages). Edit data, then rebuild |
| `contracts/` | OpenAPI, 13 JSON Schemas, valid and invalid examples |
| `apps/api/` | Hub API (FastAPI, SQLAlchemy Core, Alembic). Tests in `apps/api/tests/` |
| `apps/web/` | React + Vite UI; `npm run dev:mock` runs with no backend |
| `intelligence/docintel/` | Page triage, parser adapters (Docling, pdfplumber), OCR, CDR normaliser |
| `intelligence/aiengine/` | Ollama client, validation chain (quote and number checks, GeM regex fallback) |
| `intelligence/worker/` | Worker runtime (lease, heartbeat, checkpoint) and HTTP hub client |
| `tools/mock_worker/` | Fixture worker used by the UI until the real worker exists |
| `experiments/` | P1 benchmark scripts and reports (`experiments/reports/E-0x.md`) |
| `eval/` | Evaluation dataset manifest, labels, templates, metrics harness |
| `deploy/` | Docker Compose, database init, `.env.example` (real `.env` is git-ignored) |
| `docs/` | P0-P2 baseline, standards, phase status, decisions |
| Continuity files (this folder) | `PROJECT_CONTEXT.md`, `TASK_STATUS.md`, `NEXT_TASK.md`, `IMPLEMENTATION_LOG.md`, `KNOWN_ISSUES.md`, `ARCHITECTURE_DECISIONS.md` |

Source tender PDFs live outside the repository: `D:\Government Tender Analysis\Material Given By Manager-20261102T134317Z-1-001\Material Given By Manager\` (hashes in `eval/manifest.yaml`).

## 5. Stack actually in use (all provisional until Gate 3; see ARCHITECTURE_DECISIONS.md)

Python 3.13 (not 3.14), FastAPI 0.162, SQLAlchemy 2.1, Alembic 1.20, PostgreSQL 18 + pgvector 0.8.1 image, React 18 + Vite 6 + pdf.js 4, Docling 2.145.0, pdfplumber 0.11.10, RapidOCR 3.10.0, Ollama 0.40.13 with Gemma 4 E4B (development model), torch 2.11 CUDA 12.8.

## 6. Resume in a new conversation

1. Tell the agent: "Read PROJECT_CONTEXT.md, NEXT_TASK.md, TASK_STATUS.md and KNOWN_ISSUES.md, then continue NEXT_TASK."
2. Start services (Windows, from `tender-platform-docs`):

```bash
docker compose -f deploy/compose.yaml --profile mock up -d db api mock-worker
```

```bash
npm --prefix apps/web run dev
```

App: http://localhost:5173 (login in `deploy/.env`: `TIP_DEV_EMAIL`, `TIP_DEV_PASSWORD` for the reviewer; `TIP_DEV_VIEWER_EMAIL`, `TIP_DEV_VIEWER_PASSWORD` for a read-only viewer). API docs: http://127.0.0.1:8000/api/docs. Docker Desktop must be running first.

Real worker (GPU laptop). It parses documents and, since P4-01, runs the local model pass (`extract_requirements`, Gemma 4 E4B). Start Ollama first (`ollama serve`, model `gemma4:e4b`). The hub only gives a worker the job types registered for it: `gpu-worker` is registered for `parse_document,extract_requirements,reconcile_requirements`. Set `TIP_MODEL_THREADS=3` to keep the laptop usable during a model pass (slower). Set `TIP_ANSWER_CACHE=<folder outside the repo>` to reuse earlier model answers (D-007). The cache holds tender quotes, so delete it afterwards. OCR for pages without a text layer is dormant; `TIP_OCR=1` switches it on (D-009). Run the worker **instead of** the mock worker, from `tender-platform-docs`, with the P1 environment `.venv`:

```bash
docker compose -f deploy/compose.yaml --profile mock stop mock-worker
```

```bash
set -a && . deploy/.env && set +a && TIP_WORKER_TOKEN=$TIP_GPU_WORKER_TOKEN TIP_HUB_URL=http://127.0.0.1:8000 PYTHONPATH=intelligence .venv/Scripts/python -m worker --loop
```

3. Run all tests before changing anything (see `IMPLEMENTATION_LOG.md`, "How to run every check"). The M1 browser journey: `npm --prefix apps/web run e2e` (hub, a worker and the dev server must be running).
4. When you finish a task: update `TASK_STATUS.md`, append to `IMPLEMENTATION_LOG.md`, rewrite `NEXT_TASK.md`, update `KNOWN_ISSUES.md`.

## 7. Rules for the AI agent

Read before coding. One task at a time. Tests before "done". Do not change approved requirements or shared contracts silently: record a decision (`docs/decisions/`). Do not invent results. Keep tender text and secrets out of git. Names: Jason, Mithun, Darshan, Nahyan (design-time team; implementation is now one person).
