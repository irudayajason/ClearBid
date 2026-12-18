# Security review (P8)

Date 3 Dec 2026. Scope: the hub API, worker protocol, web app, database and deployment as built through P8 (contract 1.13.0). Method: code reading against Document 09 and the OWASP API Top 10, plus the automated tests named below. This is a self-review by the developer, not an independent penetration test.

## Checked and in place

| Area | What is in place | Evidence |
|---|---|---|
| Authorisation | Every endpoint checks a permission from the role matrix server-side. All 19 permissions are tested against all 9 roles | `apps/api/tests/test_role_matrix.py` |
| Refused actions | Every 403 is audited (`access.denied`, permission, method, route) in its own transaction | `test_team.py::test_user_administration` |
| Organisation isolation | Row-level security on every organisation table. Foreign keys cited by workers are re-checked (`_visible_versions`) | `test_identity_and_isolation.py` |
| Object-level access | Every item, result, task and amendment is looked up inside the caller's organisation. Another organisation's IDs answer 404 | Same tests; RLS |
| Sessions | Random 256-bit tokens, stored hashed; HttpOnly, SameSite=Strict, Secure behind HTTPS; 12-hour expiry. Roles changed, password reset or account deactivated → sessions deleted | `test_team.py` |
| CSRF | SameSite=Strict session cookie; JSON or multipart bodies only; no state change on GET | Code reading |
| Passwords | Argon2. 12 characters minimum for new and reset passwords. Never logged or audited | `routers/team.py`, `security.py` |
| Brute force | Login limited per address and email (429, `Retry-After`). Unknown emails take as long as wrong passwords | `test_hardening.py` |
| Injection | All SQL is parameterised. The four places that insert a column name take it from a fixed allow-list | `changes.py`, `core.py`, `worker.py` (grep for f-strings in SQL) |
| Uploads | Size limit, magic-byte sniffing (PDF, DOCX, XLSX only), truncated or encrypted PDFs refused, filenames reduced to a base name, content-addressed storage with a path check | `storage.py`, `test_documents_and_audit.py` |
| XSS | React escapes text. The one place that shows highlighted search snippets renders them as text with bold spans, never as HTML | `EvidenceLibrary.tsx` |
| Headers | `nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, CSP `default-src 'none'` and `Cache-Control: no-store` on API responses. HSTS on the TLS proxy | `test_hardening.py`, `deploy/Caddyfile` |
| Audit | Hash-chained, append-only (database triggers). Restored backups verify | `test_documents_and_audit.py`; restore test in `docs/OPERATIONS.md` |
| Database privileges | The hub runs as `tip_app` (RLS) and migrates as `tip_migrator` (not a superuser). The superuser's password is not given to the hub | `deploy/db-init/02-harden.sh`; 88 tests pass as `tip_migrator` |
| Workers | Bearer tokens stored hashed. Workers see only leased jobs' documents. No database access | `test_worker_api.py` |
| Secrets in git | `.env` ignored. Repository rules check for tender files and secrets | `tools/check_repo_rules.py` |
| Retention | Deleting a closed tender's files needs a Manager's request and a different administrator's approval; both are audited | `test_team.py` |

## Open findings (not fixed)

| # | Risk | Finding | Suggested fix |
|---|---|---|---|
| S-1 | Medium | The login limit is in memory, per hub process: a restart clears it, and several processes would each count separately | Store failures in the database if the hub ever runs more than one process |
| S-2 | Medium | Worker tokens never expire | Rotate with `tip_api.admin worker …` (re-issues the token); add an expiry field later |
| S-3 | Medium | Backups (`tip.dump`, `files.tgz`) are not encrypted | Encrypt at rest where they are stored (BitLocker, or `gpg` in `backup.sh`) |
| S-4 | Low | No multi-factor sign-in | Company SSO or TOTP in R2 |
| S-5 | Low | `tip_owner` remains a superuser (PostgreSQL's bootstrap user cannot be demoted). Its password is in `deploy/.env` on the hub host | Keep `deploy/.env` readable only by the operator account |
| S-6 | Low | Dependencies were not scanned for known vulnerabilities in this review (no network scan was run) | `pip-audit` and `npm audit` in CI once the repository runs CI |
| S-7 | Low | The TLS profile was checked for configuration only, not on an office network | Test once on the office LAN before use |

No finding blocks a pilot on a single office machine or LAN.
