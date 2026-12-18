# Development Standards (T-003)

| Field | Value |
|---|---|
| Task | T-003, owner Mithun |
| Status | Proposed. Takes effect when all four members accept it in the first pull request |
| Date | 3 November 2026 |
| Based on | Document 10 sections 3, 10 and 11; Document 03 module rule; Document 04 tool versions; `agents/` rules |

## 1. Repository state found on 3 November 2026

| Finding | Effect | Action |
|---|---|---|
| The folder is not a git repository | No history, branches or reviews yet | `git init` once O-14 (git host) is decided; first commit is this baseline |
| No application code exists | Correct for P0 | Code starts in P2 (T-301), not before |
| A nested copy `tender-platform-docs/tender-platform-docs/` exists, origin unknown, with an outdated `METHON_WORK_PACKAGE.md` | The consistency checker reads it too; the zip archive includes it | Decision INT-01. Excluded from the name check until decided |
| Generated files are built by `tools/` from `data/` | Hand edits are lost on rebuild | CI rebuilds and fails on any difference |

## 2. Repository structure

Current documentation layout stays as it is. The code layout below is from Document 03 and the work packages; folders are created by the task that first needs them, not in P0.

```text
/                       numbered documents 01-10, README
docs/                   P0 baseline, standards, decisions        (this phase)
  decisions/            D-NNN decision records
ADRs/ agents/ contracts/ data/ diagrams/ registers/ rtm/ testing/ tools/   (existing)
eval/                   versioned evaluation dataset and labels  (this phase; Nahyan, Darshan)
fixtures/               small test files and golden outputs      (P1; see testing/FIXTURES.md)
apps/web/               React UI                                 (P2; Jason)
apps/api/               FastAPI modular monolith                 (P2; Mithun)
intelligence/docintel/  parse, OCR, tables, structured           (P1; Darshan)
intelligence/worker/    pull worker                              (P2; Darshan)
intelligence/aiengine/  extraction, reconciliation, compliance   (P1; Nahyan)
packs/                  versioned intelligence packs             (P7; Nahyan)
deploy/                 Docker Compose, Caddy                    (P2; Mithun)
tools/mock_worker/      fixture-returning worker                 (P2; Mithun)
e2e/                    Playwright tests                         (P3; Jason)
.github/                templates and CI                          (this phase)
```

Whether code lives in this repository is decision INT-02.

## 3. Branches

- `main` is protected: no direct pushes, CI must pass, one review.
- Work branches: `<name>/<task-id>-<slug>`, lowercase, for example `darshan/t-102-parser-adapter`.
  - `<name>` is one of `jason`, `mithun`, `darshan`, `nahyan`.
  - `<task-id>` is a Document 10 task, for example `t-005`. Use `chore` only for repository housekeeping.
- Delete branches after merge. Live no longer than about three working days.
- Milestones are tags: `m0`, `m1`, `m2`, `m3`, `m4`, `rc1`, `r1`. There is no long-lived integration branch.
- `tools/check_repo_rules.py --branch <name>` checks a branch name.

## 4. Commits

[Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) with the task ID in the scope:

```text
<type>(<task-id>): <imperative summary, max 72 characters>

<why, not what>

Refs: FR-xx, NFR-xx
```

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`, `contract`. Use `contract` for any change under `contracts/`; it needs approval from both teams. Add `!` after the scope for a breaking change.

Example: `docs(t-005): add page triage pre-labels for the four sample tenders`.

## 5. Pull requests

- Use the template in `.github/pull_request_template.md`. It carries the Definition of Done from Document 10 section 3.
- Small: aim for under 400 changed lines, excluding generated files.
- One reviewer. Shared interfaces (`contracts/`, `/worker` paths, generated types) need a reviewer from the other team.
- A requirement ID or task ID is required. Requirement IDs are never renumbered or reused.
- Stay inside your work package's allowed paths. Anything outside needs the owner's review.

## 6. Coding standards

| Area | Rule | Tool (Document 04, provisional until Gate 3) |
|---|---|---|
| Python | 3.13.x, not 3.14 (`outlines` limit); type hints on public functions; `pyproject.toml` per package | ruff (lint and format), mypy strict on `intelligence/` and `apps/api/` |
| TypeScript | `strict: true`; no `any` in exported types; types generated from contracts, never hand-written | ESLint, Prettier, tsc |
| Module rule | A module exposes a service interface; no cross-module table access; `intelligence/` imports nothing from `apps/` | import-linter in CI |
| Contracts | Edit only through `tools/build_contracts.py`; never edit generated types | Contract tests both sides |
| Errors | Stable error codes; RFC 9457 problem documents (`error.schema.json`) | Contract tests |
| AI output | Never stored as fact without a verified quote; unknown stays unknown | AI regression suite |
| Numbers and dates | Computed in code, never by a model | Unit tests |
| Secrets | Never committed; `.env` files ignored; `.env.example` only | Secret scan in CI |
| Tender data | Real tenders, company documents and pre-bid replies are not committed; only hashes, labels and cleared extracts | `check_repo_rules.py` blocks PDFs outside `fixtures/` |
| Logs | No document text or personal data in logs | Review |
| Tests | Critical features: tests first. Every bug fix adds a test | pytest, Vitest, Playwright |

## 7. CI baseline

`.github/workflows/ci.yml` runs on every pull request and on `main`. It assumes GitHub (O-14 open); the same commands run locally.

| Job | Command | Status |
|---|---|---|
| Repository rules | `python tools/check_repo_rules.py` | Active |
| Consistency | `python tools/check_consistency.py` | Active (1,960 checks passed on 3 Nov 2026) |
| Generated files up to date | rebuild, then `git diff --exit-code` | Active once git exists |
| Lint, types, unit, import rules | ruff, mypy, ESLint, pytest | Added by T-301 with the first code |
| Licence and secret scan | to be chosen in T-301 | Planned |
| AI regression | GPU laptop, manual or nightly | Planned (Document 10 section 11) |

## 8. Documentation structure

| Kind | Where | Rule |
|---|---|---|
| Formal design | `01`-`10` documents | Change by pull request; bump the document version and revision history |
| Requirements | `data/requirements.yaml` then rebuild | IDs preserved |
| Architecture decisions | `ADRs/` via `data/extras.yaml` | Supersede, do not rewrite |
| Stakeholder and team decisions | `docs/decisions/` | Evidence required |
| Phase status and gates | `docs/PHASE_STATUS.md` | Updated at each gate |
| Open questions, risks | `registers/` | Never delete; mark answered |

## 9. Evidence labels in documents

Keep using the labels in the README: Confirmed stakeholder requirement, SRS-derived, Clarification from meeting, Sample-derived observation, Technical inference, Proposed improvement, Open question, Approved architecture decision. Nothing may carry the last label until a gate approves it.
