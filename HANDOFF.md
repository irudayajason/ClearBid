# HANDOFF: Tender Intelligence Platform

Written 26 Nov 2026 for moving to a new computer. Read this first, then `PROJECT_CONTEXT.md`, `NEXT_TASK.md`, `TASK_STATUS.md` and `KNOWN_ISSUES.md`. Those continuity files stay authoritative; this file adds what they do not cover: machine setup, data that lives outside git, and agent gotchas.

Repository: `https://github.com/DarshanKumarM8/Tender-Intelligence` (private), branch `main`. The repo root is the folder `tender-platform-docs/`. One person develops it with one AI coding account.

---

## 1. Project overview and architecture

**Purpose.** A local-first platform for an IT partner that bids on Indian government tenders (GeM and buyer portals). A bid team uploads a tender package: the GeM bid PDF, a 200+ page RFP, pre-bid replies and addenda. The system:
- reads every page;
- extracts requirements, each with an exact quote and page box;
- flags conflicts between documents;
- leaves every decision to a human reviewer, with an audit trail.

The only real tender loaded is **Bank of Baroda: DPDP consent management platform**. It has three documents: the RFP (214 pages), the GeM bid and the pre-bid replies.

**Fixed principles (never break them):**
- Evidence or abstain: an item without a verified quote is not shown.
- Numbers, dates and money are handled by code, never by AI.
- AI never creates ground-truth labels.
- Conflicts go to humans; the system never picks a winner.
- Originals are immutable.
- Data is isolated per organisation (RLS).
- Important actions are audited in a hash-chained log.

```text
Browser (React 18 + Vite 6 + pdf.js 4)  --/api/v1-->  Hub: FastAPI 0.162 modular monolith (Docker)
                                                        |  PostgreSQL 18 + pgvector 0.8.1 (Docker, port 55432), RLS per org
                                                        |  file store = Docker volume "files"
                                                        ^
                                                        | /api/v1/worker/* (bearer token; pull: lease, heartbeat, checkpoint, result)
Worker (native Python 3.13 .venv, GPU laptop): docintel (Docling 2.145, pdfplumber, RapidOCR unused)
                                               + aiengine (Ollama 0.40 -> gemma4:e4b)
```

- **Workers never touch the database.** If no worker is running, jobs wait in the queue.
- **The hub gives a worker only the job types listed in its `capabilities`** (in the database `worker` table).
- **Job types:**
  - `parse_document`: Docling, then sections, rule requirements and GeM fields;
  - `extract_requirements`: the Gemma model pass, merged with the rule items;
  - `reconcile_requirements`: the rule-based conflict check, queued automatically after the last parse.
- **The contract between hub and worker is `contracts/`** (OpenAPI 1.13.1 and JSON Schemas). Changing it needs a decision record (`docs/decisions/D-00x`), an example and a contract test.

### Directory map (repo root = `tender-platform-docs/`)

| Path | What |
|---|---|
| `01_`…`10_*.md` | Formal design docs (SRS in 02, roadmap in 10). Source of truth for scope |
| `PROJECT_CONTEXT.md`, `TASK_STATUS.md`, `NEXT_TASK.md`, `IMPLEMENTATION_LOG.md`, `KNOWN_ISSUES.md`, `ARCHITECTURE_DECISIONS.md` | Continuity files. Update all of them after every task |
| `data/` + `tools/build_*.py` | Sources for generated docs, contracts and work packages. Edit `data/`, then rebuild. CI fails if the generated files differ |
| `contracts/` | `openapi.yaml` (1.13.1), schemas, valid and `invalid/` examples, `VERSIONING.md` |
| `apps/api/` | Hub: `tip_api/main.py` (`create_app` factory), `routers/core.py` (tenders, documents, requirements, conflicts, dashboard), `routers/worker.py` (worker API, result apply, conflict auto-queue, date fill), `routers/review.py`, `admin.py` (CLI), `audit.py`, `security.py`. Migrations in `migrations/versions/0001`…`0004`. Tests in `tests/` |
| `apps/web/` | React UI: `src/pages/` (Login, Tenders = portfolio dashboard, Workspace = tabs Overview / Documents and requirements / Conflicts), `src/components/`, `src/api/client.ts` (real) and `mock.ts`, `e2e/` (Playwright: `m1.spec.ts`, `dashboard.spec.ts`) |
| `intelligence/docintel/` | `pipeline.py` (parse + coverage guard), `triage.py`, `adapters/` (Docling, pdfplumber), `cdr.py` (normalised parse), `sections.py` (outline from numbering), `obligations.py` (rule requirements, modality, category, REJECTION regex), `gem_fields.py` (GeM template fields), `reconcile.py` (9-fact conflict check), `ocr.py` (unused, OCR deferred) |
| `intelligence/aiengine/` | `llm.py` (Ollama client; temperature 0, seed 7, num_ctx 8192), `windows.py` (numbered units, about 6,000-character section-aware windows), `extract.py` (prompt, JSON schema, split retry, validate, merge), `validate.py` (quote and number checks, confidence) |
| `intelligence/worker/` | `__main__.py` (job handlers), `runtime.py` (lease, heartbeat, checkpoint), `hub_http.py` |
| `tools/` | Build, consistency and repo-rule checks; `mock_worker/` (fixture worker for UI tests) |
| `experiments/` | Benchmark scripts and reports (`reports/E-0x.md`, `P4-01.md`). Raw outputs with tender text are git-ignored |
| `eval/` | Dataset manifest (hashes only), label templates, metrics. `eval/sources/` and `eval/private/` are git-ignored |
| `deploy/` | `compose.yaml` (db, api, mock-worker profile), `db-init/01-roles.sh`, `.env.example` |
| `docs/` | Decisions D-001…D-006, `DEMO_26_NOV_2026.md`, `P4_01_PLAN.md`, `M1_SIGNOFF.md`, stakeholder feedback |
| `.github/workflows/ci.yml` | CI jobs: docs-and-contracts, api, intelligence, web, e2e. It has never run yet (first push is 26 Nov) |

### Entry points
- **Web:** `npm --prefix apps/web run dev`, at http://localhost:5173. Vite proxies `/api` to `127.0.0.1:8000`. `dev:mock` runs with no backend.
- **Hub:** Docker service `api`. Its container runs `alembic upgrade head && uvicorn tip_api.main:create_app --factory`. API docs at http://127.0.0.1:8000/api/docs; health at `/api/v1/health`.
- **Worker:** `python -m worker --loop` with `PYTHONPATH=intelligence`.
- **Admin CLI:** `python -m tip_api.admin` with one of:
  - `org "<org>"`
  - `user "<org>" <email> "<name>" <roles,csv>` (password from `TIP_NEW_PASSWORD`)
  - `worker "<org>" <name> <capabilities,csv>`, which prints the token once.

---

## 2. Current state

### Update 3 Dec 2026: all phases built

P4-04, P6a, P5, P6b, P7 and P8 were built after this file was written (decisions D-010 to D-015). The sections below
are from 26 Nov; where they differ, these points win:
- **Database roles:** the hub migrates as `tip_migrator`, which is not a superuser (`TIP_MIGRATOR_USER` and `TIP_MIGRATOR_PASSWORD` in `deploy/.env`); `tip_owner` is for maintenance only. See `docs/OPERATIONS.md` section 2.
- **Backups:** use `deploy/scripts/backup.sh` and `restore.sh`, not the raw `pg_dump` commands below.
- **New machine:** `deploy/install.sh` replaces the manual first start.
- **Worker capabilities:** `parse_document,extract_requirements,reconcile_requirements,map_compliance,evaluate_pack`.
- **Hub test command:** connect as `tip_migrator` (`TIP_OWNER_DSN=postgresql+psycopg://tip_migrator:$TIP_MIGRATOR_PASSWORD@127.0.0.1:55432/tip`).

### Complete and verified (25 Nov 2026)
- **P0 to P3, milestone M1:**
  - login with roles;
  - tender and document upload;
  - Docling parse with a page coverage guard;
  - GeM bid metadata with page boxes;
  - review (approve, correct, reject) that never overwrites the original;
  - audit log, RLS;
  - worker lease, heartbeat and resume.
- **P4-00:** document outline (`sections.py`) and rule requirement candidates (`obligations.py`); workspace redesign.
- **P4-01:** the local model pass with Gemma 4 E4B (D-005, contract 1.5.0).
  - On the RFP: 102 windows, 0 lost (27 needed the split retry); 2,067 items returned, 1,592 passed the checks.
  - 901 of 1,097 rule items confirmed; 744 model-only items added.
- **P4-02:** deterministic conflicts (D-006, contract 1.6.0), portfolio dashboard, tender overview, archive.
  - On the real tender: 2 critical conflicts (MSE and startup relaxation: GeM bid "No" against RFP p. 77 "Rs. 7.50 Crores"). Of the 9 facts compared, 5 agree and 2 are not stated in the RFP.
- **P4-03 (26 Nov):** requirement context and the bid checklist (D-007, contract 1.7.0).
  - List items carry their lead-in. Buyer terms are "For information" and hidden by default. The model never makes an item mandatory on its own.
  - The Checklist tab finds all 18 Annexure 01 documents, 12 eligibility proofs, EMD and ePBG, with status and owner.
  - The opt-in model answer cache (`TIP_ANSWER_CACHE`) lets post-processing re-run in about a minute.
  - Numbers: `experiments/reports/P4-03.md`.
- **Last test run (25 Nov, before P4-03; see `IMPLEMENTATION_LOG.md` for the 26 Nov run):**
  - intelligence 55, API 46 and web 18 tests pass; tsc and build clean;
  - Playwright M1 and dashboard journeys pass;
  - `check_consistency` passes (2,351 checks); `check_repo_rules` 0 failures; 10 contract negatives rejected.

### Work in progress
- **The working tree is clean.** One local commit, `3246c62`, plus this file. No files are half-edited.
- **The first push to GitHub** may not have happened. Check with `git status -sb`. If it hasn't, the user runs `git push -u origin main`.
- **P4-03 is done but not committed** as of the evening of 26 Nov. Check with `git status`.
- **Next:** P4-04 corrigenda (needs a real corrigendum and the user's precedence decision), or the speed fixes.

### Known problems (full list: `KNOWN_ISSUES.md`)
- **Requirement quality was weak (26 Nov, fixed the same day by P4-03; the remaining limits are KI-37 to KI-41).** Before the fix, a random sample of 37 stored items gave:

  | Found by | Items | Real bidder requirements in the sample |
  |---|---|---|
  | rules and model | 906 | about 3 in 4 |
  | model only | 750 | about 1 in 3 |
  | rules only | 210 | about 1 in 2 |

  Causes:
  1. List items lose their lead-in sentence ("The bidder shall deliver:" becomes a bare "Failover Testing").
  2. Buyer-rights, address and boilerplate text is not filtered out.
  3. Model-only items default to `mandatory`: 722 of 750 are marked mandatory, though only 41 contain an obligation word. The modality fallback in `aiengine/extract.py` (validate/merge) takes the model's label when the words don't decide.
  4. The UI shows a flat list of about 1,900 items rather than a checklist.
- **KI-02: no accuracy is measured.** E-04 needs human labels for RFP pp. 21-33 and 76-80. GEM-BOB labels are not filled yet (`eval/labels/BOB-DPDP/0.2.0/gem_metadata.csv`).
- **KI-25:** Table A gives 88 of 90 rows; M2 needs 90.
- **KI-28:** the model pass is slow, about 40-45 minutes for the RFP.
- **KI-32:** about half the model's thresholds are dropped, because number words ("three") don't match digits.
- **KI-33:** the conflict check covers only 9 GeM facts.
- **KI-11 and KI-12:** the text layer is read twice, and Docling is reloaded for every job. RFP parsing takes about 3 minutes against 34 s for Docling alone.
- **KI-29:** re-parsing a document replaces the merged list with rules-only items; the model pass must be rerun.
- **KI-14:** the mock worker and the real worker both take `parse_document`. Run only one.
- **Workarounds already made:**
  - **KI-36:** the real tender's dates were filled by a direct SQL update, outside the audit trail.
  - **KI-27:** a one-off SQL update corrected `disqualifying` on 330 rows.
  - **`gpu-worker` capabilities** were set by a direct `UPDATE worker SET capabilities` (token untouched).
  - **15 test tenders were archived** through the API.

---

## 3. Key decisions and gotchas

### Decisions (don't undo them)
- **D-004: headings come from numbering**, because Docling marks every heading as one level. Categories come from the nearest heading that names one.
- **D-005: the model is a second reader, never the only one.**
  - Each window is a set of numbered units, and the model must cite a unit id and copy the quote exactly.
  - Each quote is checked against the unit **and** the PDF page; a threshold number must appear in the quote.
  - Modality comes from the words first. Confidence is calculated, never asked of the model.
  - Merged items record `found_by`.
  - A checkpoint after each window lets the job resume.
- **D-006: conflicts use fixed rules, no AI.** A newer check supersedes open conflicts; resolved conflicts keep their decision. Which document wins after a corrigendum is still open (KI-34).
- **"May reject the bid" (`disqualifying`)** is set only when the text matches `REJECTION` in `docintel/obligations.py`. Neither the model nor the rules may guess it.
- **The UI stays React 18 with plain CSS** (`apps/web/src/styles.css`), not Tailwind. That was decided before the 26 Nov demo; a migration would be a separate decision.
- **Workers pull jobs and keep no database access** (ADR-002). PostgreSQL is mandatory (SF-07). Remote AI providers may be optional, never required (SF-08). OCR is deferred (SF-09, KI-04).
- **Python 3.13, not 3.14.** Docling and torch wheels need 3.13.

### Tried and failed, or to avoid
- **`num_predict` 3072 truncated 27 of 102 windows.** The fix is the split retry (`ask_split`, `MAX_SPLITS = 2`), not a bigger limit: that is slower and still truncates.
- **The model labelled 343 items "may reject"** before the REJECTION gate was added; only 21 actually said so.
- **Splitting on full stops broke at "Rs.", "No." and "i.e."** That is why `SENTENCE` in `obligations.py` handles abbreviations (KI-30).
- **Pre-bid Q&A tables became false requirements.** `QA_HEADER` now skips them.
- **The model pass at full CPU makes the laptop unusable.** Always set `TIP_MODEL_THREADS=3`.

### Non-obvious constraints (agent gotchas)
- **Secrets live only in `deploy/.env`** (git-ignored). Never print or read their values in a session. Scripts load them with `set -a; . deploy/.env; set +a`.
- **Tender PDFs and tender text never go in git.** `.gitignore` covers `*.pdf`, raw experiment outputs and `apps/web/test-results/` (the screenshots show tender pages). `tools/check_repo_rules.py` enforces this.
- **The old nested copy `tender-platform-docs/tender-platform-docs/`** (2 Nov) is git-ignored and stays on disk only. Don't treat it as source.
- **Windows Git Bash:**
  - heredocs with backslashes break (`\b` becomes a backspace). Write Python scripts to a scratch file and run them with `.venv/Scripts/python -I`;
  - `stat -c` works, but there is no `pip` inside the uv venvs. Use `uv pip … --python .venv/Scripts/python.exe`.
- **The hub URL for the worker is `http://127.0.0.1:8000`.** Paths carry the `/api/v1` prefix.
- **Database column names:** `tender.id` (not `tender_id`); `job.state` (not `status`); `job_result.received_at` (no `created_at`).
- **Roles:** the app role `tip_app` can't read the `worker` table, so use `w.capabilities` from the lease context. Use the `tip_owner` role for admin SQL:

  ```bash
  docker compose -f deploy/compose.yaml exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
  ```

- **Worker exit code 4:** the worker stops when the hub goes away, which happened after machine restarts. Start Docker, the db and api, and Ollama, then the worker.
- **Rebuild the api image after any hub change:**

  ```bash
  docker compose -f deploy/compose.yaml --profile mock up -d --build api
  ```

- **`apps/web/src/contracts/generated.ts` is generated** (git-ignored) by `npm run gen:types`, which runs automatically with `dev`, `build` and `test`.
- **The dashboard e2e test skips itself** unless the real BoB tender is loaded.
- **`apps/web/src/api/mock.ts` must change with `client.ts`.** The web tests use the mock.

---

## 4. New machine setup and environment

### Tools and versions (old machine)

| Tool | Version | Note |
|---|---|---|
| Windows 11 + Git for Windows (Git Bash) | any recent | Commands below are Bash unless marked |
| Docker Desktop | 29.9.2 (Compose v5.6.1) | WSL2 backend |
| Node.js / npm | 24.19.0 / 11.11.1 | CI uses Node 24 |
| Python | 3.13.0 | Not 3.14 |
| uv | 0.11.7 | Creates both venvs |
| Ollama | 0.40.14 | Model `gemma4:e4b` (6.6 GB) |
| NVIDIA GPU | RTX 4050 Laptop 6 GB, driver 592.82 | torch 2.11.0+cu128. The CPU works too (slower); set `TIP_DEVICE` |

### Install

```bash
git clone https://github.com/DarshanKumarM8/Tender-Intelligence.git tender-platform-docs && cd tender-platform-docs
cp deploy/.env.example deploy/.env    # then fill every key listed below
```

Worker and tools venv (repo root `.venv`). There is no requirements file for it yet; these are the pins in use:

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/Scripts/python.exe torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .venv/Scripts/python.exe docling==2.145.0 docling-core==2.105.0 docling-ibm-models==4.0.4 docling-parse==7.24.2 pdfplumber==0.11.10 pypdfium2==5.14.0 rapidocr==3.10.0 onnxruntime==1.31.1 httpx==0.28.1 pydantic==2.14.2 jsonschema==4.26.0 referencing==0.37.0 rfc3339-validator==0.1.4 pyyaml==6.0.3 pytest==9.2.0
```

API test venv (`apps/api/.venv`):

```bash
uv venv --python 3.13 apps/api/.venv && uv pip install --python apps/api/.venv/Scripts/python.exe -r apps/api/requirements.txt
```

Web:

```bash
npm --prefix apps/web ci && npx --prefix apps/web playwright install chromium
```

Model:

```bash
ollama pull gemma4:e4b
```

### First start on an empty database

```bash
docker compose -f deploy/compose.yaml up -d --build db api
A="docker compose -f deploy/compose.yaml exec -T"
$A api python -m tip_api.admin org "<org name>"
$A -e TIP_NEW_PASSWORD="<reviewer password>" api python -m tip_api.admin user "<org name>" "<reviewer email>" "<name>" bid_desk,presales,manager
$A -e TIP_NEW_PASSWORD="<viewer password>" api python -m tip_api.admin user "<org name>" "<viewer email>" "<name>" viewer
$A api python -m tip_api.admin worker "<org name>" gpu-worker parse_document,extract_requirements,reconcile_requirements   # prints the token once -> TIP_GPU_WORKER_TOKEN
```

Put the same emails, passwords and token into `deploy/.env`.

### Moving the existing data (not in git)
The Bank of Baroda tender, its parses, reviews and audit log live in Docker volumes `tip_db` and `tip_files`. To keep them, on the **old** machine:

```bash
docker compose -f deploy/compose.yaml exec -T db pg_dump -U tip_owner -Fc tip > tip.dump
docker run --rm -v tip_files:/f -v "$PWD":/b alpine tar czf /b/tip_files.tgz -C /f .
```

On the new machine, start `db` only, then restore:

```bash
docker compose -f deploy/compose.yaml exec -T db pg_restore -U tip_owner -d tip --clean < tip.dump
```

Unpack `tip_files.tgz` into the `tip_files` volume, then start `api`. Use the **same** `TIP_OWNER_PASSWORD` and `TIP_APP_PASSWORD`.

Also copy, outside the repo:
- the source PDFs: `D:\Government Tender Analysis\Material Given By Manager-…\` (hashes in `eval/manifest.yaml`);
- `eval/private/` and `eval/sources/`, if they exist;
- `deploy/.env`, by a private channel.

### Daily run

```bash
docker compose -f deploy/compose.yaml up -d db api          # Docker Desktop first
npm --prefix apps/web run dev                               # http://localhost:5173
ollama serve                                                # if not already running
set -a; . deploy/.env; set +a; TIP_WORKER_TOKEN="$TIP_GPU_WORKER_TOKEN" TIP_HUB_URL=http://127.0.0.1:8000 TIP_WORKER_NAME=gpu-worker TIP_MODEL_THREADS=3 PYTHONPATH=intelligence PYTHONIOENCODING=utf-8 .venv/Scripts/python -u -m worker --loop
```

For UI-only work without a GPU, use the mock worker instead (never both):

```bash
docker compose -f deploy/compose.yaml --profile mock up -d mock-worker
```

### Tests and build (from the repo root)

```bash
cd apps/api && set -a && . ../../deploy/.env && set +a && TIP_OWNER_DSN="postgresql+psycopg://tip_owner:$TIP_OWNER_PASSWORD@127.0.0.1:55432/tip" TIP_APP_DSN="postgresql+psycopg://tip_app:$TIP_APP_PASSWORD@127.0.0.1:55432/tip" .venv/Scripts/python -m pytest tests -q; cd ../..
cd intelligence && ../.venv/Scripts/python -m pytest tests -q; cd ..
cd apps/web && npx vitest run && npx tsc -b && npm run build; cd ../..
.venv/Scripts/python tools/check_consistency.py && .venv/Scripts/python tools/check_repo_rules.py && .venv/Scripts/python tools/check_contract_examples.py
set -a; . deploy/.env; set +a; npm --prefix apps/web run e2e     # needs hub + worker + dev server
```

After a contract change, run `tools/build_contracts.py`, then `tools/build_examples.py`, then `npm run gen:types`.

### Environment variable keys (placeholders only; never commit values)

**`deploy/.env`** (git-ignored; read by Compose, the worker command, API tests and e2e):

| Key | What, and where the value comes from |
|---|---|
| `TIP_OWNER_PASSWORD` | Postgres owner (`tip_owner`) password. Choose one; keep it if you restore a dump |
| `TIP_APP_PASSWORD` | App role (`tip_app`) password, set by `db-init/01-roles.sh` at first database start |
| `TIP_WORKER_TOKEN` | Mock worker token, from `tip_api.admin worker "<org>" mock-worker parse_document` |
| `TIP_GPU_WORKER_TOKEN` | Real worker token, from `tip_api.admin worker "<org>" gpu-worker parse_document,extract_requirements,reconcile_requirements` |
| `TIP_DEV_EMAIL` / `TIP_DEV_PASSWORD` | Reviewer login, created with `tip_api.admin user …` |
| `TIP_DEV_VIEWER_EMAIL` / `TIP_DEV_VIEWER_PASSWORD` | Read-only viewer login, created the same way |
| `TIP_DB_PORT` (optional) | Host port for Postgres, default `55432` |

**Hub container** (set in `compose.yaml`, built from `.env`): `TIP_OWNER_DSN`, `TIP_APP_DSN`, `TIP_STORAGE_DIR`, `TIP_CONTRACTS_DIR`. Optional: `TIP_COOKIE_SECURE`, `TIP_LEASE_SECONDS`, `TIP_MAX_UPLOAD_MB`. The admin CLI reads `TIP_NEW_PASSWORD`.

**Worker shell** (exported at launch, not in a file):
- `TIP_WORKER_TOKEN` (= `$TIP_GPU_WORKER_TOKEN`), `TIP_HUB_URL`, `TIP_WORKER_NAME`, `PYTHONPATH=intelligence`;
- optional: `TIP_MODEL_THREADS`, `TIP_MODEL` (default `gemma4:e4b`), `TIP_OLLAMA_URL` (default `http://127.0.0.1:11434`), `TIP_DEVICE` (`auto`, `cuda` or `cpu`), `TIP_WORKER_TMP`.

**e2e:** `E2E_BASE_URL` (optional, default `http://localhost:5173`) plus the `TIP_DEV_*` keys above.

---

## 5. Claude Code workspace config

- **No `.claude/` folder inside the repo.**
- **The launch config sits one level up, in `D:\Government Tender Analysis\.claude\launch.json`** (not tracked). Recreate it in the parent of the clone; it lets `preview_start` name `tip-web` start the web app:

  ```json
  {"version":"0.0.1","configurations":[{"name":"tip-web","runtimeExecutable":"npm","runtimeArgs":["--prefix","tender-platform-docs/apps/web","run","dev"],"port":5173}]}
  ```

  If you open Claude Code inside the repo folder itself, use `"runtimeArgs":["--prefix","apps/web","run","dev"]`.
- **Auto-memory** (not tracked): `~/.claude/projects/D--Government-Tender-Analysis/memory/`. It holds `MEMORY.md` and `project-knowledge-baseline.md`. Copy the folder across if you want it, renaming it to match the new project path.
- **No project hooks, custom commands, agents or MCP servers** are needed to build or run the project. No user-level `~/.claude/settings.json` exists.
- **Optional tools used during development** (desktop app; not needed): the built-in browser preview (`preview_start`), the Claude Docs connector (for the workflow document "How the tender analysis works") and the Artifact tool.
- **Not installed:** the GitHub CLI (`gh`). Pushes use plain `git` with Git Credential Manager.
- **Auto mode blocked `git push` from the agent on 26 Nov** as "sensitive information leakage". The user pushes, or adds a Bash allow rule for `git push` in the new machine's Claude settings.

---

## 6. Immediate next steps (in priority order)

1. **Get the new machine running and confirm it.**
   - Do the setup in section 4 and restore the data dump.
   - Run every test command. Open http://localhost:5173 and check that the Bank of Baroda tender shows its 2 MSE and startup conflicts.
   - Confirm `git status -sb` shows `main` tracking `origin/main`.
2. **P4-04, corrigenda (FR-22).** Show what a corrigendum changes. It needs a real corrigendum and the user's precedence decision first (KI-34).
3. **Requirement quality, the remaining part:**
   - KI-37: decide, from the E-04 labels, whether the hidden model suggestions are worth showing;
   - KI-38: running-text documents for the checklist.
4. **Get the human labels done** (the user's job; AI must not create them). GEM-BOB metadata, and RFP pp. 21-33 and 76-80. Then run E-04 to get the first accuracy number. Without it there is no M2 claim.
5. **Speed and cost** (about a day):
   - KI-11 and KI-12: read the text layer once, and keep Docling loaded;
   - KI-28: skip windows with no obligation words;
   - KI-32: accept number words in the threshold check.

   Also ask the stakeholder for the 20-30 additional tenders they offered (listed as missing in `registers/SOURCE_REGISTER.md`).
