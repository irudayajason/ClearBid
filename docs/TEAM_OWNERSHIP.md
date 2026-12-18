# Team Ownership

| Field | Value |
|---|---|
| Status | Proposed, from Document 10 section 9 and the work packages; pending Gate 6 |
| Date | 3 November 2026 |
| Names | Jason, Mithun, Darshan, Nahyan. Earlier drafts and some prompts misspell Mithun and Nahyan; `tools/check_repo_rules.py` rejects the misspellings |

## 1. Teams

| Team | Members | Mission |
|---|---|---|
| Team 1: Application Platform and Workflow | Jason, Mithun | The hub, the user interface, workflow, data and operations |
| Team 2: Document Intelligence and AI | Darshan, Nahyan | Reading tenders, extracting requirements, evidence and compliance, quality measurement |

Team 1 builds against the mock worker and fixture results; Team 2 builds against sample tenders and runs from the command line. They meet at the contracts and integrate at each milestone.

## 2. Feature ownership (Document 10 section 9)

| Feature group | Team | Primary | Supporting |
|---|---|---|---|
| Intake, versions | T1 | Mithun | Jason |
| Parsing, OCR, tables, CDR | T2 | Darshan | Nahyan |
| Structured extractors, worker | T2 | Darshan | Nahyan |
| LLM extraction, conflicts, rules | T2 | Nahyan | Darshan |
| Retrieval, compliance, evaluation, packs | T2 | Nahyan | Darshan |
| Review, evidence viewer, tracker, decision UX | T1 | Jason | Mithun |
| API, DB, identity, workflow, audit, jobs, ops | T1 | Mithun | Jason |

Requirement owners (67 requirements in `data/requirements.yaml`): Mithun 22, Nahyan 22, Darshan 13, Jason 10. The per-requirement list is in `rtm/RTM.csv`.

## 3. Paths each person may change

| Person | Allowed paths (from `data/work_packages.yaml`) |
|---|---|
| Jason | `apps/web/`, `e2e/` |
| Mithun | `apps/api/`, `deploy/`, `.github/`, `tools/mock_worker/` |
| Darshan | `intelligence/docintel/`, `intelligence/worker/`, `eval/parser/`, `fixtures/pdf/`, `fixtures/golden/cdr/` |
| Nahyan | `intelligence/aiengine/`, `eval/`, `packs/`, `fixtures/golden/requirements/`, `fixtures/golden/compliance/` |
| Shared, review needed | `contracts/`, `ADRs/`, numbered documents, `data/`, `docs/`, `registers/` |

Contract ownership is in [`CONTRACTS_PLAN.md`](CONTRACTS_PLAN.md) section 1.

## 4. P0 task ownership

| Task | Title | Owner | Contributors | State on 3 Nov 2026 |
|---|---|---|---|---|
| T-001 | Hardware inventory | Mithun | All | 1 of 4 measured |
| T-002 | Stakeholder decision meeting | Jason | All | Checklist ready; meeting not held |
| T-003 | Repository and standards | Mithun | Team 1 | Drafted; awaiting team acceptance |
| T-004 | Contracts v1 review | Mithun, Darshan, Nahyan | All | Pre-review done; meeting not held |
| T-005 | Ground truth | Nahyan, Darshan | Team 2 | Structure and pre-labels; 0 human labels |
| T-006 | Hard and unread RFP pages | Darshan | Team 2 | Page map ready; reading not started |

## 5. Work package rule

Each member works from `team_work_packages/<NAME>_WORK_PACKAGE.md`. The identity rule there applies to people and to their AI coding agents: work only inside your package; change shared contracts only after review.
