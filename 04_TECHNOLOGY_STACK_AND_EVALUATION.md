# 04 Technology Stack Evaluation and Selection

| Field | Value |
|---|---|
| Document ID | TIP-DOC-04 |
| Version | 0.2 |
| Status | Proposed, awaiting Gate 3 |
| Date | 2 November 2026 |
| Owner | Darshan and Nahyan (AI layers), Mithun and Jason (platform layers) |
| Purpose | Justify the stack and show what is still unproven |
| Scope | All runtime, test and operations tools |
| Related documents | 03, 05, 09, ADRs |
| Assumptions | Darshan's laptop is the reference machine until others are inventoried |
| References | Section 7 |

**Revision history:** 0.1, 2 Nov 2026, first draft. 0.2, 3 Nov 2026, P1 results added in section 5a; no choice is approved.

## 1. Status of this report

**Update 3 November 2026:** E-01, E-02, E-03 and part 1 of E-05 have been run on the reference laptop (section 5a). E-04 and part 2 of E-05 are blocked on human labels; E-06 and E-07 are scheduled for weeks 6-8 (decision INT-03). The paragraph below is the original 2 November status.

**No benchmark in this report had been run on 2 November.** Versions and licences were read on 2 November 2026 from PyPI, npm, GitHub and Hugging Face APIs. Parser, OCR, model and retrieval choices are provisional until the R0 experiments in section 5 finish. The only hands-on evidence so far is Phase 1 extraction with pdfplumber, pypdf and pdftotext.

Status terms: **Final** = recommended now, low risk. **Provisional** = needs the named experiment. **Unresolved** = needs a stakeholder decision.

Licence classes: **OSS** = open-source licence. **Open-weight** = weights have their own terms. **Restricted** = free but limited. **Paid** = proprietary.

## 2. Decision matrix

| Layer | Recommendation | Version | Licence | Status | Rejected alternatives and why |
|---|---|---|---|---|---|
| Language (backend, AI) | Python | 3.13.x | PSF, OSS | Final | 3.14: `outlines` requires below 3.14. Java, Node: split the team from the AI stack |
| Package manager | uv | latest at Phase 2 | MIT/Apache, OSS | Final | Plain pip is slower with no lock by default |
| API framework | FastAPI + Pydantic | 0.162.0, 2.14.2 | MIT | Final | Django 6.1.2 (BSD): strong admin, but heavier fit with shared Pydantic contracts |
| ORM, migrations | SQLAlchemy + Alembic | 2.1.6, 1.20.1 | MIT | Final | Raw SQL: more boilerplate |
| Database | PostgreSQL + pgvector | 18.6, 0.8.7 | PostgreSQL, pgvector-licence (OSS) | Final | SQL Server Express: proprietary, free-edition limits; SQLite: weak for multi-user writers; separate vector DB: not needed |
| Full-text search | PostgreSQL FTS | with above | OSS | Provisional (E-07) | Elasticsearch, OpenSearch: too heavy |
| File store | Filesystem volume behind a `BlobStore` interface | n/a | n/a | Final | MinIO: repository archived, AGPL |
| Jobs | PostgreSQL lease table + worker HTTP API | n/a | n/a | Final | Celery 5.6.3 and Redis: extra service, assumes broker access; Procrastinate 3.10: good, but needs DB access from workers; Temporal: too heavy |
| Workflow | Explicit state machines in code | n/a | n/a | Final | Temporal, Camunda: disproportionate; `transitions` 0.9.3 is optional |
| Web framework | React + TypeScript + Vite | 19.3.1, 7.0.2, 8.3.5 | MIT, Apache-2.0 | Final | Next.js: no SSR need; server templates: weak for evidence viewer |
| Data fetching | TanStack Query | 5.105.2 | MIT | Final | Plain fetch |
| PDF viewer | pdfjs-dist | 6.5.438 | Apache-2.0 | Final | Commercial SDKs: paid |
| Auth | Built-in sessions + argon2-cffi | 25.1.0 | MIT | Final for R1 | Keycloak 26.8.1: good but heavy; adopt if SSO is required |
| Primary parser | Docling | 2.145.0 | MIT (code) | **Provisional (E-01)** | See section 3 |
| Fallback table extraction | pdfplumber + pypdfium2 | 0.11.10, 5.14.0 | MIT; BSD/Apache | Provisional (E-01) | PyMuPDF 2.0: AGPL or commercial |
| DOCX, XLSX | python-docx, openpyxl | 1.2.0, 3.1.5 | MIT | Final | |
| OCR | RapidOCR, with Tesseract fallback | 3.10.0, 5.5.4 | Apache-2.0 | **Provisional (E-02)** | PaddleOCR 3.7.0 (Apache): candidate if accuracy needs it; Surya weights restricted |
| LLM runtime | Ollama in development, llama.cpp server as candidate | 0.40.13, 0.8.0 | MIT | **Provisional (E-03)** | vLLM 0.33.0 (Apache): best with large GPU, poor fit for 6 GB; LM Studio: proprietary |
| LLM model | Benchmark shortlist in section 4 | section 4 | Apache-2.0 or MIT | **Provisional (E-03, E-04)** | Llama family: community licence, not OSS |
| Structured output | Runtime JSON-schema constraint + Pydantic validation | n/a | n/a | Provisional (E-04) | Outlines 1.3.3 (Apache): candidate. Instructor 1.17.0 (MIT): retry helper |
| Embeddings | EmbeddingGemma 2 vs BGE-M3 | HF, 2026-10-28; 2024 | Apache-2.0; MIT | **Provisional (E-06)** | EmbeddingGemma 1: gated Gemma licence |
| Reranker | bge-reranker-v2-m3 | HF | Apache-2.0 | **Provisional (E-06)** | jina-reranker-v2: CC-BY-NC |
| Annexure generation | python-docx, docxtpl; LibreOffice headless for conversion | 1.2.0, 0.20.2 | MIT, LGPL-2.1, GPL/MPL (separate process) | Provisional (R2, E-09) | |
| Backend tests | pytest, Hypothesis, Schemathesis | 9.2.0, 6.170.14, 4.33.0 | MIT, MPL-2.0, MIT | Final | |
| Frontend tests | Vitest, Playwright | 5.0.5, 1.64.1 | MIT, Apache-2.0 | Final | Cypress: fine, but Playwright covers more browsers |
| Load tests | Locust | 2.47.0 | MIT | Final | k6: AGPL tool |
| Lint, types | ruff, mypy, ESLint | 0.17.3, 2.4.1 | MIT | Final | |
| Deployment | Docker Compose + Caddy | 29.x, 2.11.7 | Apache-2.0 | Final | Kubernetes: disproportionate |
| CI | GitHub Actions, with `make ci` as the portable core | n/a | Paid service with free tier | Provisional | Woodpecker 3.20.1 or Gitea 28.3.0 are OSS fallbacks if the repo is self-hosted |
| Logs, metrics | structlog, prometheus-client | 26.1.0, 0.26.0 | MIT/Apache | Final | Grafana 13: AGPL; optional, separate ops tool, never in the runtime path |
| Secrets | Compose secrets and `.env` outside git | n/a | n/a | Final for R1 | OpenBao 2.7.2: adopt in server deployments |

**pgvector** reports `NOASSERTION` on GitHub because it uses a PostgreSQL-style licence; confirm during the Phase 0 licence scan.

## 3. Parser evaluation

| Candidate | Code licence | Weights | Fit | Verdict |
|---|---|---|---|---|
| Docling 2.145.0 | MIT | Check layout model terms in E-01 | Tables, reading order, DOCX, active project; 2026-10-29 release | **Primary** |
| Granite-Docling 258M | n/a | Apache-2.0 | Vision option for hard pages | Experiment |
| pdfplumber | MIT | None | Exact coordinates; no ML. Merged words in 770 of 1,019 pre-bid rows in Phase 1 | Fallback, needs tuning |
| pdftotext | GPL (Poppler) | None | Good text; loses row structure | Reference only, not shipped |
| Marker 2.1.0 | Apache-2.0 | **Restricted** modified OpenRAIL; paid above a revenue threshold (secondary sources) | Strong quality reported | Rejected for runtime |
| MinerU 4.1.4 | Custom licence | Check | Strong reported | Rejected until licence reviewed |
| PyMuPDF 2.0 | AGPL or commercial | None | Fast | Rejected |
| Unstructured 0.27.36 | Apache-2.0 | Varies | Broad, less table fidelity expected | Keep as comparison only |

**Correction to a stakeholder statement.** The meeting said Docling "does not use any AI" and "takes very little compute" (R2 54:58). To my knowledge it runs ML layout and table models, so E-01 measures its actual CPU and GPU cost.

## 4. LLM shortlist

The stakeholder said partners will not have strong GPUs (R2 57:44), and our reference laptop has only 6 GB VRAM. Model memory figures from blogs conflict, so they are measured in E-03, not assumed.

| Model | Licence (Hugging Face tag) | Tier | Why listed |
|---|---|---|---|
| Gemma 4 E4B | Apache-2.0 | 6 GB | Stakeholder named Gemma; small |
| Qwen 3.5 9B | Apache-2.0 | 6 to 8 GB | Community reports strong small-model quality |
| IBM Granite 4.1 8B | Apache-2.0 | 6 to 8 GB | Enterprise extraction focus |
| Phi-4 mini | MIT | 6 GB | "Microsoft-related" option in the SRS |
| Gemma 4 26B A4B | Apache-2.0 | 16 GB+ | Upgrade path if hardware allows |
| Qwen 3 14B | Check at E-03 | 12 GB+ | Upgrade path |

Already on Darshan's laptop: `gemma2:2b`, `llama3:8b`. Both are useful for pipeline smoke tests only. Llama is excluded from shipping.

**Honest risk:** a 6 GB GPU may not deliver the recall target at useful speed. E-03 gives three outcomes: pass on 6 GB; require a 12 to 16 GB GPU, which fits the stakeholder's Rs 1 to 1.5 lakh laptop budget; or fall back to optional, approved cloud for non-sensitive tenders.

## 5. Technical Evaluation Matrix: experiments to run

All results start as **Not run**. Dataset: `testing/EVALUATION_DATASET.md`.

| ID | Question | Method | Pass criterion | Owner | Decides |
|---|---|---|---|---|---|
| E-01 | Which parser keeps tables? | Docling vs pdfplumber hybrid vs Granite-Docling on RFP pp.21-33, 76-80, PB pp.1-5, GEM-BOB | 90 of 90 Table A rows; 100% marks; page time recorded | Darshan | ADR-006 |
| E-02 | Which OCR handles no-text PDFs? | RapidOCR, Tesseract, PaddleOCR on GEM-SIDBI | 100% key field accuracy after validation | Darshan | ADR-007 |
| E-03 | Which model runs usefully? | Shortlist with fixed chunks; record tokens/s, VRAM, RAM, temperature throttling | Full 214-page run within 4 hours | Nahyan | ADR-009 |
| E-04 | Which extraction is accurate? | Compare models and prompts on labelled set | Recall at least 0.95 mandatory; F1 at least 0.90 | Nahyan | ADR-009 |
| E-05 | Does a sliding pass beat RAG for recall? | Compare on eligibility set | Choose higher recall | Nahyan | ADR-010 |
| E-06 | Which retrieval finds evidence? | Embeddings, BM25, hybrid, rerank on labelled pairs | Recall@10 at least 0.90 | Nahyan | ADR-011 |
| E-07 | Does PostgreSQL FTS suffice? | Exact terms, part numbers | Recall@10 at least 0.95 for exact terms | Nahyan | ADR-011 |
| E-08 | Does the stack work offline? | Disconnect network and run the flow | Pass | Darshan | NFR-16 |
| E-09 | Can annexures stay faithful? | DOCX conversion across 22 annexures | Reviewer accepts 80% with minor edits | Darshan | R2 |
| E-10 | Do reviewers actually save time? | Timed UAT against manual baseline | At most 20% of baseline | Jason | NFR-09 |

## 5a. Results from P1 (3 November 2026)

Measured on the reference laptop (RTX 4050 6 GB, i5-13420H, 15.6 GB RAM). One tender package only (Bank of Baroda), and automatic references only, because no human labels exist. Full reports are in `experiments/reports/`; raw results are in `experiments/results/`; every script is in `experiments/`.

| ID | Status | Key measurements | Pass? | Proposed effect |
|---|---|---|---|---|
| E-01 | Run | Docling: Table A 90/90, marks add up (100), 0.16 s per page on GPU, but **silently dropped body text on 5 of 214 pages** (including an eligibility clause on p. 80). pdfplumber: 90/90 serials, marks lost, merged words in the pre-bid table | Table A and marks: Docling only, on the pages tested | ADR-006: Docling plus a mandatory per-page coverage guard with pdfplumber fallback |
| E-02 | Run (Tesseract, PaddleOCR not run) | RapidOCR direct: word recall 0.996 and number recall 1.00 on rendered RFP pages; GeM key fields 6/7. Docling OCR mode: 2/7 | **No** (6/7, not 7/7); SIDBI unverified | ADR-007: RapidOCR direct; layout-aware GeM field pairing; human check of SIDBI |
| E-03 | Run | Gemma 4 E4B: all on GPU (4.5 GB), 83 tokens/s, full RFP about 0.35 h projected. Qwen 3.5 9B 3.65 h and Granite 4.1 8B 2.34 h (40-45% on CPU). Phi-4 mini failed (empty output, timeout). Quote faithfulness 0.42-0.65 | Yes for Gemma, Granite, Qwen (time only) | ADR-009: Gemma 4 E4B for development; Granite second; Phi-4 mini dropped |
| E-04 | **Blocked** | No human labels | Unknown | Accuracy and the hardware decision wait for this |
| E-05 | Part 1 run | Top-10 retrieval reaches 30% of obligation sentences, top-20 56%; exhaustive windows 100% (98 windows) | Exhaustive higher (context coverage) | Supports ADR-010 |
| E-06, E-07 | **Not run (scheduled weeks 6-8)** | Protocol ready | Unknown | ADR-011 unchanged; INT-03 |

**Plain statement for the stakeholder:** the 6 GB laptop is fast enough to read a 214-page tender with a small local model in well under an hour. Whether it reads accurately enough is not yet known, because that needs labelled answers that do not exist yet. Every finding comes from one bank tender.

## 6. Cost

Core runtime software cost is Rs 0. Real costs: electricity, a hub machine if none exists, an optional GPU laptop at the stakeholder's Rs 1 to 1.5 lakh figure, and hosted Git and CI within free tiers.

## 7. Sources

Primary, read 2 November 2026: PyPI JSON API, npm registry, GitHub repository API, Hugging Face model API, endoflife.date for PostgreSQL and Python. Secondary, not treated as proof: [Marker licence discussion](https://www.marktechpost.com/2026/07/24/datalab-marker-v2-vs-mineru-docling-and-liteparse-benchmark-breakdown/?noamp=mobile), [Surya OCR 2 card](https://huggingface.co/datalab-to/surya-ocr-2), [local LLM guides](https://www.mayhemcode.com/2026/06/best-local-llms-for-4gb-6gb-and-8gb.html).
