# Operations runbook

Written 3 Dec 2026 with P8 (decision D-015). Commands run from the repository root in Git Bash unless marked. Secrets live only in `deploy/.env` (git-ignored); no command below prints them.

## 1. Install on a clean machine

Needs Docker Desktop (running), Git for Windows, Python 3.13 with `uv`, Node 24, and Ollama with `gemma4:e4b` for the worker.

```bash
git clone https://github.com/DarshanKumarM8/Tender-Intelligence.git tender-platform-docs && cd tender-platform-docs
deploy/install.sh "<organisation name>" <admin email> "<admin name>"     # asks for the admin password (not echoed)
```

`install.sh` does the following:
- creates `deploy/.env` with random database passwords, including the non-superuser migration role `tip_migrator`;
- starts the database and hub, and creates the organisation and its first administrator;
- writes the GPU worker's token to `deploy/.env`.

Then set up the worker and web app as in `HANDOFF.md` section 4: the two venvs, `npm ci`, and starting the worker.

Tested on 3 Dec 2026 on a second stack beside the live one (`COMPOSE_PROJECT_NAME=tipci`, `TIP_DB_PORT=55441`, `TIP_API_PORT=8011`):
- the install finished;
- the schema was owned by `tip_migrator`, which is not a superuser;
- all 88 hub tests passed against it, connected as that role.

## 2. Database roles (D-015)

| Role | Superuser | Used by | Purpose |
|---|---|---|---|
| `tip_owner` | Yes (PostgreSQL's bootstrap user; it cannot be demoted) | People, for maintenance only | `psql` sessions, backups |
| `tip_migrator` | No (CREATEDB only) | The hub, for migrations and owner tasks | Owns the database, schema and every table |
| `tip_app` | No | The hub, for requests | Always subject to row-level security |

The hub never holds `tip_owner`'s password.
- **New installs** get this from `deploy/db-init/02-harden.sh`.
- **An older database** is moved with `deploy/scripts/harden-db.sh`. This was applied to the live database on 3 Dec 2026, after a backup in `backups/before-hardening-*`.
- **Undo:** see the script's header.

## 3. Daily run

```bash
docker compose -f deploy/compose.yaml up -d db api
npm --prefix apps/web run dev                       # http://localhost:5173
set -a; . deploy/.env; set +a; TIP_WORKER_TOKEN="$TIP_GPU_WORKER_TOKEN" TIP_HUB_URL=http://127.0.0.1:8000 \
  TIP_WORKER_NAME=gpu-worker PYTHONPATH=intelligence PYTHONIOENCODING=utf-8 .venv/Scripts/python -u -m worker --loop
```

The worker must have every job type it should take in its capabilities:
- `parse_document`, `extract_requirements`, `reconcile_requirements`;
- `map_compliance` (P5) and `evaluate_pack` (P7).

To add them, re-issue the token: `python -m tip_api.admin worker "<org>" gpu-worker <capabilities,csv>`, which prints the new token once.

## 4. Office use over HTTPS (profile `lan`)

```bash
npm --prefix apps/web run build
echo "TIP_COOKIE_SECURE=1" >> deploy/.env; echo "TIP_SITE_ADDRESS=tenders.office.lan" >> deploy/.env
docker compose -f deploy/compose.yaml --profile lan up -d
```

- **How it serves:** Caddy serves the built web app and forwards `/api` to the hub, with a certificate from its own local authority. Install that authority's root certificate on office machines once (see `deploy/Caddyfile`), or replace it with the company's certificate.
- **Not yet tested:** this profile was not tried on an office network; only `docker compose config` was checked.

## 5. Backup, restore and upgrade (NFR-12)

```bash
deploy/scripts/backup.sh                    # backups/<UTC time>: tip.dump, files.tgz, SHA256SUMS, VERSION
deploy/scripts/restore.sh backups/<folder> --yes
```

A backup holds tender documents. Keep it out of git (`backups/` is ignored) and in protected storage.

What restore does:
1. checks the checksums;
2. stops the hub;
3. replaces every database object except extensions, creating them as `tip_migrator`;
4. starts the hub, which applies any newer migrations;
5. restores the files.

**Tested on 3 Dec 2026.** The live database (migration 0009, 19 MB) was restored into an empty second stack. The hub upgraded it to 0011. All 12 compared tables had identical row counts (10,876 requirements, 347 audit events), and the audit hash chain verified. The test stack and the copy were then deleted.

**Upgrade:**
1. `deploy/scripts/backup.sh`;
2. `git pull`;
3. `docker compose -f deploy/compose.yaml up -d --build api` (migrations run at start);
4. check `/api/v1/health` and the web app;
5. to undo, restore the backup with the previous code checked out.

## 6. Offline operation (NFR-16, E-08)

Nothing in the platform calls the internet:
- the worker reads models from the local Hugging Face cache and Ollama on the same machine;
- the hub and database are local.

`intelligence/tests/test_offline.py` (run with `TIP_OFFLINE_TEST=1`) does a real Docling parse with every outbound connection blocked. It passed on 3 Dec 2026 in about 100 s, with no connection attempted.

Set `HF_HUB_OFFLINE=1` in the worker's shell to make an offline machine fail fast instead of trying to download models.

## 7. Security settings

| Setting | Default | Notes |
|---|---|---|
| `TIP_LOGIN_MAX_FAILURES` / `TIP_LOGIN_WINDOW_S` | 5 failures / 900 s | Per address and email. 6× the limit per address. 429 with `Retry-After` |
| `TIP_COOKIE_SECURE` | 0 | Set 1 behind HTTPS |
| Session lifetime | 12 h | `Settings.session_hours` |

The security review is in `docs/SECURITY_REVIEW_P8.md`.
