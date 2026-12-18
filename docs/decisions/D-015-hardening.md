# D-015 Hardening for release (P8)

| Field | Value |
|---|---|
| Date | 3 Dec 2026 |
| Status | Accepted (built and tested). The usability study, the UAT and the TLS profile on an office network still need people and are not done |
| Contract | 1.13.1 (patch): error code `E_RATE_LIMITED` (429) and the security headers documented. No schema or path change |
| Requirements | NFR-12 (backup and restore), NFR-16 (offline), FR-19 (sign-in protection), Document 09, Gate 7 |

## Decision

1. **Login rate limit.**
   - Failed sign-ins are counted per (address, email) and per address in a sliding window: 5 per email and 30 per address in 15 minutes by default (`TIP_LOGIN_MAX_FAILURES`, `TIP_LOGIN_WINDOW_S`).
   - Past the limit, sign-in answers 429 `E_RATE_LIMITED` with `Retry-After`, even for the right password. A success clears the count.
   - The count is in memory, because the hub is one process in R1 (finding S-1).
2. **Security headers on every hub response.**
   - Always: `nosniff` and `Referrer-Policy: no-referrer`.
   - Everywhere except document content and the API docs: `X-Frame-Options: DENY`, CSP `default-src 'none'; frame-ancestors 'none'`, and `Cache-Control: no-store` on API JSON.
   - Document content is left alone so the browser's PDF viewer works.
3. **A non-superuser migration role.**
   - PostgreSQL never lets its bootstrap user (`tip_owner`) lose superuser rights. So a new role `tip_migrator` (NOSUPERUSER, CREATEDB) owns the database, schema and every table and function, and the hub migrates as it.
   - `pgcrypto` and `vector` are installed in the database and in `template1` by the superuser, because pgvector is not a trusted extension.
   - New installs get this from `deploy/db-init/02-harden.sh`; existing databases from `deploy/scripts/harden-db.sh`. That script was applied to the live database on 3 Dec 2026 after a backup.
4. **Backup, restore and upgrade.**
   - `backup.sh`: `pg_dump` custom format, the file store as tar, checksums, and the server and migration version.
   - `restore.sh`: checks the checksums and stops the hub. It replaces every object except extensions, creating them as the migration role. It then starts the hub, which migrates to the current version.
   - Tested on the live data in a second stack (see `docs/OPERATIONS.md`).
5. **Clean-machine install.** `deploy/install.sh` makes `.env` with random secrets, starts the stack, creates the organisation and administrator, and issues the worker token. It was tested on a second stack, and all 88 hub tests passed against that stack as `tip_migrator`.
6. **Offline.** A real Docling parse runs with every outbound connection blocked (`intelligence/tests/test_offline.py`, opt-in because it takes about 100 s).
7. **TLS front end.** Caddy in compose profile `lan` (`deploy/Caddyfile`): it serves the built web app and forwards `/api`, with a local certificate authority and HSTS.
8. **Self-review.** `docs/SECURITY_REVIEW_P8.md` lists what is in place, with evidence, and 7 open findings, none blocking a pilot.
9. **The usability study (E-10) and UAT** have a ready protocol: `docs/UAT_AND_USABILITY_PROTOCOL.md`.

## Consequences and limits

- `tip_owner` keeps superuser rights for maintenance. The hub does not have its password, but `deploy/.env` on the host does (finding S-5).
- Restore replaces data. Test it on a second stack first, as described in `docs/OPERATIONS.md`.
- Gate 7 cannot be passed until people run the UAT and the timed study.
