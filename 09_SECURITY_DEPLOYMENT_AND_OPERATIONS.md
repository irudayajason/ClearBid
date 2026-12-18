# 09 Security, Deployment and Operations

| Field | Value |
|---|---|
| Document ID | TIP-DOC-09 |
| Version | 0.1 |
| Status | Proposed, awaiting Gate 2 and Gate 7 |
| Date | 2 November 2026 |
| Owner | Mithun, with Darshan for workers |
| Purpose | Define protection, installation and operations |
| Scope | Team deployment profile; Solo and Server variations |
| Related documents | 03, 04, 07, 08 |
| Assumptions | Trusted office LAN or VPN; hub hardware unconfirmed |
| References | OWASP ASVS, OWASP Top 10, OWASP LLM Top 10 as checklists |

**Revision history:** 0.1, 2 Nov 2026, first draft.

## 1. Stakeholder view

Tender and pricing data stays on company machines. Only signed-in staff see it, based on their role. Every important action is recorded. Backups can restore the system after a failure.

## 2. Assets

Commercial prices (highest), company financials and POs, unpublished compliance positions, credentials, audit trail, intelligence packs.

## 3. Threat model

| ID | Threat | Example | Control |
|---|---|---|---|
| TH-01 | Malicious file | Crafted PDF exploits parser | Type checks, limits, unprivileged worker, sandboxed container |
| TH-02 | Zip bomb, path traversal | ZIP in a tender package | Ratio and path checks |
| TH-03 | Prompt injection | Tender text instructs model to mark compliant | Text treated as data, schema-limited output, no tools, verified quotes, human review |
| TH-04 | Stolen session | Shared office laptop | HttpOnly, Secure, SameSite cookies; idle timeout |
| TH-05 | Privilege misuse | Viewer sees prices | Server-side checks, audited denial |
| TH-06 | Rogue worker | Stolen worker laptop | Per-worker token, revocable; temporary files removed; disk encryption recommended |
| TH-07 | Data leak to cloud | Developer enables remote LLM | Off by default, admin flag, audit, offline test |
| TH-08 | Audit tampering | Admin edits history | No update grants, hash chain |
| TH-09 | Cross-organisation leak | Retrieval without filter | RLS, filter tests |
| TH-10 | Vulnerable dependency | Library CVE | Lock files, pip-audit, npm audit, image scan |
| TH-11 | Malicious model | Pickle file | Prefer safetensors or GGUF, pinned hashes |
| TH-12 | Loss of data | Disk failure | Backups, restore drills |
| TH-13 | Poisoned learning | Wrong correction enters rules | Approved-only, second check, regression gate |
| TH-14 | XSS from tender content | Rendered extracted text | Escape output, strict CSP |

## 4. Authentication and authorization

- Argon2id password hashing; minimum length 12; lockout and rate limits.
- Server-side sessions, 12-hour absolute and 30-minute idle timeout.
- MFA is optional in R1 and planned with OIDC.
- **Login is required** in this design. The meeting mentioned "either I log in or without logging in" (R2 1:01:03) but also "they'll have credentials" (R2 17:55). Role-based access cannot work without identity. This needs confirmation (O-07).
- Role matrix: Document 07. Checks sit in the service layer, not only in the UI.

## 5. Organisation isolation

`organization_id` plus PostgreSQL Row-Level Security on every owned table. The application sets the tenant per transaction. Automated tests try cross-organisation reads (NFR-14).

## 6. Data protection

| Layer | Control |
|---|---|
| In transit | TLS by Caddy, internal CA on LAN |
| At rest | Full-disk encryption on hub and worker (BitLocker, FileVault, LUKS); encrypted backups |
| Files | Immutable, hashed, served only through authorised API |
| Logs | No document text, prices or secrets |
| Temp files | Deleted after each job; startup sweep |
| Secrets | Compose secrets, never in git; rotation documented |

## 7. Audit logging

Log: login, permission denial, upload, download, review, conflict resolution, decision, task transition, export, role change, pack activation, setting change. Retention follows the tender record.

## 8. Dependency security

Lock files, `pip-audit`, `npm audit`, container scan by Trivy (Apache-2.0), licence scan in CI. High findings block a release.

## 9. Hardware requirements

See [Hardware Inventory](registers/HARDWARE_INVENTORY.md). These minimums are estimates until E-03.

| Machine | Minimum (provisional) | Notes |
|---|---|---|
| Browser client | Any modern laptop | Chromium, Firefox or Safari |
| Hub | 4 cores, 16 GB RAM, 500 GB SSD | Always on |
| CPU-only worker | 8 cores, 16 GB | Parsing; slow for LLM |
| GPU worker | 6 GB VRAM (to be proven), 16 GB RAM, 100 GB free | E-03 may raise this to 12 GB+ |

## 10. Installation

```bash
git clone <repo> && cd <repo>
cp deploy/.env.example deploy/.env
docker compose -f deploy/compose.yaml up -d
docker compose -f deploy/compose.yaml exec api tip-admin migrate
docker compose -f deploy/compose.yaml exec api tip-admin create-admin
```

**Worker, on a GPU laptop:**

```bash
tip-admin worker create --name darshan-laptop   # on hub, prints a token
uv tool install tip-worker
tip-worker run --hub https://hub.local --token-file worker.token
```

Windows workers run natively so Ollama uses the NVIDIA GPU directly; Linux workers may use containers.

## 11. Configuration

| Key | Default | Meaning |
|---|---|---|
| `TIP_ALLOW_REMOTE_LLM` | false | Permit non-local LLM |
| `TIP_MAX_UPLOAD_MB` | 200 | Upload limit |
| `TIP_SESSION_IDLE_MIN` | 30 | Idle timeout |
| `TIP_BACKUP_DIR` | `/backups` | Backup target |
| `TIP_LLM_ENDPOINT` | `http://127.0.0.1:11434/v1` | Worker LLM |
| `TIP_ACTIVE_PACK` | set by admin | Intelligence pack |

## 12. Monitoring

| Signal | Source | Alert (in admin view for R1) |
|---|---|---|
| Hub health | `/health` | Down |
| Queue age | Jobs table | Oldest job over 2 hours |
| Worker heartbeat | Worker table | None seen for 30 minutes during active queue |
| Failure rate | Jobs | More than 20% in a day |
| Disk | Host | Over 80% |
| Backup age | Backup job | Over 26 hours |
| Latency, errors | prometheus-client | p95 and 5xx rate |
| LLM throughput | Run manifest | Fall of over 50% from baseline, such as thermal throttling |

Logs are structured JSON with `trace_id`, linking request to job to audit event.

## 13. Backup and restore

| Item | Method | Frequency |
|---|---|---|
| Database | `pg_dump` plus WAL for Server profile | Nightly |
| File store | Incremental copy | Nightly |
| Packs, config | Included | Nightly and at change |

Keep 7 daily and 4 weekly copies, with one copy off the hub, such as an external encrypted drive. Database and files back up in one window, and orphans are reconciled on restore.

**Restore drill, every release:**

```bash
docker compose -f deploy/compose.yaml down
tip-admin restore --from /backups/<date> --verify
docker compose -f deploy/compose.yaml up -d
tip-admin verify-integrity
```

## 14. Upgrades

1. Back up.
2. Read release notes.
3. Pull pinned images.
4. Run migrations.
5. Run smoke tests.
6. Roll back to the prior image and restore if needed.

Workers declare their schema version; the hub refuses incompatible workers with a clear message.

## 15. Recovery procedures

| Failure | Action |
|---|---|
| Worker offline | Jobs wait; start another worker |
| LLM out of memory | Job fails retryable; use a smaller context or model |
| Job stuck | Lease expires; admin can cancel and retry |
| DB corrupt | Restore last backup; re-upload newer files |
| Hub dies | Restore on another machine; workers point at the new URL |
| Wrong pack | Roll back; rerun affected tenders if required |

## 16. Troubleshooting

| Symptom | Check |
|---|---|
| Upload fails | File type, size, disk space |
| Job queued forever | Worker running, token valid, capabilities match |
| Worker cannot connect | URL, CA trust, firewall |
| Model very slow | Laptop on power, GPU in use, temperatures |
| Text looks wrong | Page quality report, OCR route |

## 17. Security verification checklist (release gate)

- [ ] Role allow and deny tests pass
- [ ] RLS isolation tests pass
- [ ] Injection and XSS tests pass
- [ ] Upload abuse tests pass
- [ ] Prompt injection fixture yields no status change
- [ ] Secrets scan clean
- [ ] Dependency and image scans have no high findings
- [ ] Licence scan clean
- [ ] Audit immutability test passes
- [ ] Offline test passes
- [ ] Backup restored on a clean machine
