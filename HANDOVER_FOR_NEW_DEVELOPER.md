# Handover: Tender Intelligence Platform

Written 3 Dec 2026 for a developer joining the project. Read this first, then `NEXT_TASK.md`. Older notes in `HANDOFF.md` (26 Nov) cover moving machines; where they differ, this file and `docs/OPERATIONS.md` win.

- **Repository:** `https://github.com/DarshanKumarM8/Tender-Intelligence` (private), branch `main`, last commit `3887091`. The repository root is the folder `tender-platform-docs/`.
- **Owner:** Darshan. Ask him for access to the repository, the tender PDFs and a `deploy/.env` (sent privately, never by git or chat).

---

## 1. What the platform does

An Indian IT partner bids on government and bank tenders (GeM portal and buyer sites). One tender is a package of documents: the GeM bid PDF, a 200+ page RFP, pre-bid replies and corrigenda. Today the bid desk reads it all by hand.

The platform:
1. reads every page of every document (Docling; pages it could not read are listed, never hidden);
2. extracts requirements, each with an exact quote and its box on the page;
3. flags conflicts between documents, for example the GeM bid saying "no MSE relaxation" while the RFP gives one;
4. builds the bid checklist;
5. links corrigendum amendments to the items they change;
6. checks eligibility against the company's own records;
7. gives a manager a go/no-go brief;
8. maps each technical requirement to evidence in our product documents;
9. exports the compliance sheet;
10. tracks who does what by when.

**A person decides everything.** The machine proposes, and every proposal carries its source.

### Principles that must never be broken

| Principle | What it means in code |
|---|---|
| Evidence or abstain | An item without a quote found in the PDF text is dropped, never shown. "Compliant" needs a verified quote (the hub refuses it otherwise) |
| Numbers, dates and money by code | The model never decides a threshold. 200 CC never meets 2000 CC (`aiengine/validate.py`, `docintel/compliance.py`) |
| AI never creates ground-truth labels | Evaluation labels are made by people reading the PDF. Do not generate them |
| Conflicts go to humans | The system never picks the winning document |
| Originals are immutable | Document versions, audit events, decisions and task history are protected by database triggers |
| Data isolation | Every table is row-level-security scoped to an organisation |
| Everything important is audited | Hash-chained `audit_event` table; refused actions (403) are audited too |
| Tender text never in git | `.gitignore` covers PDFs, Office files and backups; `tools/check_repo_rules.py` enforces it |
| Secrets only in `deploy/.env` | Git-ignored. Never print, paste or commit its values |

---

## 2. Status

### Built and tested (all planned phases, P0 to P8)

| Phase | What | Decision record | Contract |
|---|---|---|---|
| P0 to P3 | Docs, contracts, hub, worker, upload, parse, GeM fields, review, audit (milestone M1) | D-001 to D-003 | 1.0 to 1.3 |
| P4-00 to P4-03 | Outline, rule and model requirements, conflicts, dashboard, checklist, job timings, OCR (built, switched off) | D-004 to D-009 | 1.4 to 1.8 |
| P4-04 | Document versions, corrigenda, speed fixes | D-010 | 1.9.0 |
| P6a | Tender lifecycle, company records, eligibility rules, go/no-go brief and decision | D-011 | 1.10.0 |
| P5 | Evidence library and search, compliance mapping, review, OEM sign-off, QCBS scoring, Excel/Word/JSON export | D-012 | 1.11.0 |
| P6b | Tasks, user administration, role matrix, read-only closed tenders, retention | D-013 | 1.12.0 |
| P7 | Feedback triage, regression set, intelligence packs with a gate and rollback | D-014 | 1.13.0 |
| P8 | Login rate limit, security headers, HTTPS proxy, non-superuser migration role, backup/restore, install script, offline test | D-015 | 1.13.1 |

Every decision record is in `docs/decisions/`.

**Last full check (3 Dec 2026), all passing:**

| Check | Result |
|---|---|
| Hub tests (PostgreSQL) | 88 |
| Intelligence tests | 86, plus an opt-in offline test |
| Web tests | 30, plus type check and production build |
| Playwright journeys | 5 |
| Consistency checks | 1,882 |
| Repository rules | 0 failures |
| Negative contract examples | 13 rejected |

### It is NOT production-ready

The code is complete. What is missing needs people or real documents:

1. **No accuracy is measured.** Nobody has labelled the RFP yet (experiment E-04). Milestones M2, M3 and M4 all depend on this. This is the biggest gap.
2. **The corrigendum reader, compliance mapping and eligibility rules have only seen synthetic test documents** (KI-42). We need a real corrigendum, real product datasheets and real company documents.
3. **Table A gives 88 of its 90 rows (KI-25).** Two rows fail their quote check on the real RFP.
4. **The user acceptance test and the timed usability study have not been run.** The protocol is ready in `docs/UAT_AND_USABILITY_PROTOCOL.md`.
5. **The HTTPS profile has never been tried on the office network.**
6. **GitHub CI ran for the first time on the last push;** check whether it passed (Actions tab).

The full prioritised list is in `NEXT_TASK.md`; known issues are in `KNOWN_ISSUES.md`.

---

## 3. Architecture

```text
Browser: React 18 + Vite 6 + pdf.js (apps/web)
   |  /api/v1, HttpOnly session cookie
   v
Hub: FastAPI modular monolith in Docker (apps/api)  ---  PostgreSQL 18 + pgvector (Docker, port 55432)
   ^                                                      file store: Docker volume "files"
   |  /api/v1/worker/*  bearer token: lease, heartbeat, checkpoint, result
   |
Worker: native Python 3.13 on the GPU laptop (intelligence/)
   docintel  = Docling parse, coverage guard, rules, GeM fields, checklist, corrigenda, compliance, regression
   aiengine  = Ollama client (gemma4:e4b), model pass, quote/number validation, pack settings
```

- **Workers never touch the database.** They pull jobs, and with no worker running, jobs wait.
- **Job types:**
  - `parse_document` (Docling, plus rules, GeM fields, checklist and corrigendum amendments);
  - `extract_requirements` (the local model pass, about 45 min for a 200-page RFP);
  - `reconcile_requirements` (conflicts, queued automatically);
  - `map_compliance`;
  - `evaluate_pack`.
- **Some work is done by the hub itself**, in plain code with no model: eligibility, the brief, library indexing and search (PostgreSQL full text), scoring and exports.
- **The contract** between hub, worker and browser lives in `contracts/`: OpenAPI 1.13.1 plus JSON Schemas. It is **frozen**, so any change needs a decision record, an example and a contract test (see `contracts/VERSIONING.md`).

### Database roles

| Role | Used by | Note |
|---|---|---|
| `tip_owner` | People, for maintenance only | Bootstrap superuser |
| `tip_migrator` | Hub migrations | Owns the schema; not a superuser |
| `tip_app` | Hub requests | Subject to row-level security |

---

## 4. Repository map

| Path | What |
|---|---|
| `01_` … `10_*.md` | Formal design documents. 02 is the SRS (FR-xx requirements), 06 the database and API, 07 workflows and the role matrix, 08 testing, 10 the roadmap |
| `PROJECT_CONTEXT.md`, `TASK_STATUS.md`, `NEXT_TASK.md`, `IMPLEMENTATION_LOG.md`, `KNOWN_ISSUES.md` | Continuity files. **Update them after every task** |
| `docs/decisions/D-001` … `D-015` | Why each thing was built the way it was. Read D-010 to D-015 for the latest phases |
| `docs/OPERATIONS.md` | Install, daily run, backup and restore, HTTPS, roles |
| `docs/SECURITY_REVIEW_P8.md` | What is in place and 7 open security findings |
| `contracts/` | `openapi.yaml`, `schemas/` (generated), `examples/` (valid and `invalid/`), `VERSIONING.md` |
| `data/` + `tools/build_*.py` | Sources for generated docs and schemas. **Edit `tools/build_contracts.py`, never the schema JSON** |
| `apps/api/tip_api/` | Hub code, listed below |
| `apps/api/migrations/versions/0001` … `0011` | Alembic migrations (run on hub start) |
| `apps/api/tests/` | Hub tests against a real PostgreSQL. `helpers.py` lets a test play the worker |
| `apps/web/src/` | `pages/` (Tenders, Workspace, Company, MyTasks, Admin, Improve, Login), `components/`, `api/client.ts` (real) + `mock.ts` (must change together) |
| `apps/web/e2e/` | Playwright: `m1.spec.ts`, `dashboard.spec.ts`, `journeys.spec.ts` |
| `intelligence/docintel/` | `pipeline.py`, `obligations.py` (rules), `gem_fields.py`, `checklist.py`, `reconcile.py`, `corrigendum.py`, `compliance.py`, `regression.py` |
| `intelligence/aiengine/` | `llm.py`, `extract.py` (model pass), `validate.py`, `windows.py`, `pack.py` |
| `intelligence/worker/__main__.py` | Job handlers |
| `deploy/` | `compose.yaml`, `Caddyfile`, `install.sh`, `db-init/`, `scripts/` (backup, restore, harden-db), `.env.example` |
| `eval/` | Dataset manifest (hashes only), label templates. `eval/sources/` and `eval/private/` are git-ignored |
| `experiments/` | Benchmark scripts and reports (`reports/E-0x.md`, `P4-0x.md`) |

The hub's code is split by area:
- `routers/`: `core`, `worker`, `review`, `changes`, `workflow`, `company`, `compliance`, `team`, `improve`;
- `eligibility.py`, `library.py`, `scoring.py`, `exports.py`, `packs.py`, `versions.py`;
- `security.py`, which holds the permission matrix.

---

## 5. Set up a machine

Needs: Windows 11 with Git Bash (or Linux/macOS), Docker Desktop, Python 3.13 (not 3.14), `uv`, Node 24, Ollama. A GPU is optional (RTX 4050 6 GB in use); the CPU works, but slower.

```bash
git clone https://github.com/DarshanKumarM8/Tender-Intelligence.git tender-platform-docs && cd tender-platform-docs

# Option A, your own empty stack (recommended for a new developer):
deploy/install.sh "My Dev Org" you@example.com "Your Name"      # makes deploy/.env, starts db + hub, admin user, worker token

# Option B, Darshan's data: get deploy/.env and a backup folder from him privately, then
docker compose -f deploy/compose.yaml up -d db api
deploy/scripts/restore.sh <backup folder> --yes
```

Python environments:

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/Scripts/python.exe torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128   # CPU: drop the index URL
uv pip install --python .venv/Scripts/python.exe docling==2.145.0 docling-core==2.105.0 docling-ibm-models==4.0.4 docling-parse==7.24.2 \
  pdfplumber==0.11.10 pypdfium2==5.14.0 rapidocr==3.10.0 onnxruntime==1.31.1 httpx==0.28.1 pydantic==2.14.2 jsonschema==4.26.0 \
  referencing==0.37.0 rfc3339-validator==0.1.4 pyyaml==6.0.3 pytest==9.2.0
uv venv --python 3.13 apps/api/.venv && uv pip install --python apps/api/.venv/Scripts/python.exe -r apps/api/requirements.txt
```

Web and model:

```bash
npm --prefix apps/web ci && npx --prefix apps/web playwright install chromium
ollama pull gemma4:e4b
```

### Run it every day

Start Docker Desktop first; after a reboot the stack does not come back by itself.

```bash
docker compose -f deploy/compose.yaml up -d db api
npm --prefix apps/web run dev                      # http://localhost:5173  (npm run dev:mock = no backend, example data)
set -a; . deploy/.env; set +a
TIP_WORKER_TOKEN="$TIP_GPU_WORKER_TOKEN" TIP_HUB_URL=http://127.0.0.1:8000 TIP_WORKER_NAME=gpu-worker \
  PYTHONPATH=intelligence PYTHONIOENCODING=utf-8 .venv/Scripts/python -u -m worker --loop
```

- **The worker's capabilities must list every job type it should take:** `parse_document,extract_requirements,reconcile_requirements,map_compliance,evaluate_pack`. Re-issue the token with `docker compose -f deploy/compose.yaml exec api python -m tip_api.admin worker "<org>" gpu-worker <caps>`; it prints the token once.
- **After any hub change:** `docker compose -f deploy/compose.yaml up -d --build api`. Migrations run when the hub starts.

### Run the tests

```bash
# hub (connect as the migration role)
cd apps/api && set -a && . ../../deploy/.env && set +a && \
  TIP_OWNER_DSN="postgresql+psycopg://${TIP_MIGRATOR_USER:-tip_owner}:${TIP_MIGRATOR_PASSWORD:-$TIP_OWNER_PASSWORD}@127.0.0.1:55432/tip" \
  TIP_APP_DSN="postgresql+psycopg://tip_app:$TIP_APP_PASSWORD@127.0.0.1:55432/tip" .venv/Scripts/python -m pytest tests -q; cd ../..

cd intelligence && ../.venv/Scripts/python -m pytest tests -q; cd ..            # TIP_OFFLINE_TEST=1 adds the slow offline test
cd apps/web && npx vitest run && npx tsc -b && npm run build; cd ../..
.venv/Scripts/python tools/check_consistency.py && .venv/Scripts/python tools/check_repo_rules.py && .venv/Scripts/python tools/check_contract_examples.py
npm --prefix apps/web run e2e     # needs hub + worker + dev server; logins come from TIP_DEV_* in deploy/.env
```

The hub tests create and drop their own throwaway database (`tip_test_<random>`); they never touch real data. `dashboard.spec.ts` and part of `journeys.spec.ts` skip themselves unless the Bank of Baroda tender is loaded.

---

## 6. How to make a change

1. **Read the relevant decision record and SRS requirement (FR-xx)** before changing behaviour.
2. **Hub and worker changes that touch `contracts/`** need, in the same change:
   - a decision record `docs/decisions/D-0xx-*.md`;
   - an edit to `tools/build_contracts.py`, then run `build_contracts.py` and `build_examples.py`, then `npm run gen:types`;
   - a valid or invalid example;
   - a test;
   - a changelog line in `contracts/VERSIONING.md`;
   - the tables and schemas in `06_DATABASE_AND_API_SPECIFICATION.md`.

   `check_consistency.py` fails if these drift apart.
3. **Database changes:** add a new Alembic migration (`0012_…`). Every new organisation table needs:
   - `ENABLE ROW LEVEL SECURITY` with the `org_isolation` policy;
   - grants to `tip_app` (copy the pattern from `0010_team.py`).
4. **A new permission:** add it to `PERMISSIONS` in `tip_api/security.py` **and** an endpoint for it in `apps/api/tests/test_role_matrix.py`. Otherwise the matrix test fails.
5. **A web API change:** update both `src/api/client.ts` and `src/api/mock.ts`.
6. **After the task,** update `TASK_STATUS.md`, `IMPLEMENTATION_LOG.md`, `KNOWN_ISSUES.md` and `NEXT_TASK.md`, then run every check above.
7. **Before committing,** run `git status` and make sure no PDF, `.env`, backup or screenshot is staged.

---

## 7. Gotchas that cost time

- **Windows Git Bash heredocs** turn `\b` into a backspace character and break on apostrophes. Write scripts to a file and run them; don't paste regex through `<<EOF`.
- **Use Python 3.13.** Docling and torch have no 3.14 wheels.
- **Exit code 4 from the worker** means the hub went away (Docker stopped). Start Docker, the db and api, then the worker.
- **Don't run the mock worker and the real worker together:** both take `parse_document`.
- **Database column names:** `tender.id` (not `tender_id`), `job.state` (not `status`), `job_result.received_at`.
- **The `tip_app` role cannot read the `worker` table.** For admin SQL, use `docker exec tip-db-1 psql -U tip_owner -d tip`.
- **Job input** may only contain `document_version_ids`, `requirement_ids` and `options` (contract). Put anything else under `options`, as compliance and pack jobs do.
- **`pgvector` is not a trusted extension.** New databases get it from `template1` (installed by `deploy/db-init/02-harden.sh`).
- **The model pass at full CPU** makes the laptop unusable. Set `TIP_MODEL_THREADS=3` if the GPU is busy.
- **OCR is built but dormant** (D-009). Set `TIP_OCR=1` on the worker to turn it on; it costs about 30 s a page.
- **Backups and `apps/web/test-results/` contain tender pages.** Both are git-ignored; keep it that way.

---

## 8. Data you need and where it is

| Data | Where | Note |
|---|---|---|
| Bank of Baroda tender (RFP 214 pp., GeM bid, pre-bid replies) | Darshan's machine, `D:\Government Tender Analysis\Material Given By Manager…`; also in his database backup | The only real tender loaded. Hashes are in `eval/manifest.yaml` |
| Meeting transcript (stakeholder requirements) | Same folder; cited as "R2 mm:ss" in the SRS | |
| `deploy/.env` | Private, from Darshan; or made by `install.sh` | Never commit |
| Labels for E-04 | `eval/templates/requirement_labels.template.csv` → `eval/labels/` | **Must be made by a person reading the PDF** |

---

## 9. Suggested first week

1. Set up the machine with Option A and run every test (section 5).
2. Click through the app in mock mode (`npm --prefix apps/web run dev:mock`), then on your own stack with any public tender PDF.
3. Read D-010 to D-015, and `NEXT_TASK.md`.
4. Pick from the open work, in this order of value:
   1. **KI-25 (Table A 88 → 90 rows):** `docintel/obligations.py`. Needs the real RFP.
   2. **Re-measure the model pass** on the RFP after the KI-28 and KI-32 fixes; report in `experiments/reports/`.
   3. **Security findings S-1 to S-7** (`docs/SECURITY_REVIEW_P8.md`). Good small tasks: worker token expiry (S-2), dependency scanning in CI (S-6).
   4. **KI-47:** a page load can overwrite an action taken while it is loading (`pages/Workspace.tsx`).
   5. **KI-45:** per-tender compliance response codes at export.
   6. **KI-43:** embeddings for library search (pgvector is already installed), measured against E-06 and E-07.
5. Help Darshan run the UAT (`docs/UAT_AND_USABILITY_PROTOCOL.md`) with the bid desk once labels and real documents are in.

---

## 10. Open decisions (not yours to make alone)

- **O-08:** whether a paid cloud model may be used (the stakeholder suggested free Gemini keys; the recommendation was no free or multiple keys, and a fair trial only if paid cloud is approved). Remote AI must stay optional (SF-08).
- **O-05:** which product datasheets and company documents to load.
- **Gate approvals** (Document 08): no gate has been formally approved yet.

Full list: `docs/OPEN_DECISIONS.md` and `registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md`.
