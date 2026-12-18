# ClearBid (Tender Intelligence Platform): Project Documentation

Product name from 7 Dec 2026: **ClearBid**. The code and contracts keep the internal name `tip` (Tender Intelligence Platform).

Status: **Proposed.** No stakeholder approval has happened, no gate is passed, no benchmark has been run, and no application code exists yet.

This repository is the engineering plan for a local-first system that helps IT partners analyse government tenders and prepare evidence-backed bids.

## Continuing development

Start with [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), then [NEXT_TASK.md](NEXT_TASK.md). Status: [TASK_STATUS.md](TASK_STATUS.md). Plan: [docs/SINGLE_DEVELOPER_PLAN.md](docs/SINGLE_DEVELOPER_PLAN.md).

## Where to start

| You are | Read in this order |
|---|---|
| Stakeholder or mentor | [01 Blueprint](01_PROJECT_BLUEPRINT.md), [open questions](registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md), [risks](registers/RISK_REGISTER.md) |
| Team member | 01, then [10 Roadmap](10_IMPLEMENTATION_ROADMAP_AND_TEAM_EXECUTION.md), your work package, then the documents it cites |
| AI coding agent | [AGENT_PROJECT_CONTEXT](agents/AGENT_PROJECT_CONTEXT.md), other agent rules, the person's work package |

## Formal documents

| # | Document | Purpose |
|---|---|---|
| 01 | [Project Blueprint](01_PROJECT_BLUEPRINT.md) | Vision, scope, releases, risks |
| 02 | [Final SRS V1](02_FINAL_SRS_V1.md) | Authoritative requirements |
| 03 | [Architecture and Design](03_SYSTEM_ARCHITECTURE_AND_DESIGN.md) | High-level and detailed design |
| 04 | [Technology Evaluation](04_TECHNOLOGY_STACK_AND_EVALUATION.md) | Stack, licences, experiments |
| 05 | [AI and Document Intelligence](05_AI_AND_DOCUMENT_INTELLIGENCE_DESIGN.md) | Parsing, extraction, compliance, learning |
| 06 | [Database and API](06_DATABASE_AND_API_SPECIFICATION.md) | Data model and contracts |
| 07 | [Workflow](07_WORKFLOW_AND_BUSINESS_PROCESS_DESIGN.md) | Roles and state machines |
| 08 | [Testing and RTM](08_TESTING_VALIDATION_AND_RTM.md) | Verification and validation |
| 09 | [Security and Operations](09_SECURITY_DEPLOYMENT_AND_OPERATIONS.md) | Threats, deployment, recovery |
| 10 | [Roadmap and Team Plan](10_IMPLEMENTATION_ROADMAP_AND_TEAM_EXECUTION.md) | Tasks, milestones, ownership |

## P0 baseline (week 1)

Start at [docs/PHASE_STATUS.md](docs/PHASE_STATUS.md) for the Gate 1 report.

| File | Purpose |
|---|---|
| [IMPLEMENTATION_BASELINE](docs/IMPLEMENTATION_BASELINE.md) | Pinned documents, scope, missing inputs |
| [OPEN_DECISIONS](docs/OPEN_DECISIONS.md) | Stakeholder checklist, confirmed facts, decision records |
| [TEAM_OWNERSHIP](docs/TEAM_OWNERSHIP.md) | Teams, features, paths, P0 tasks |
| [DEVELOPMENT_STANDARDS](docs/DEVELOPMENT_STANDARDS.md) | Branches, commits, PRs, coding rules, CI |
| [HARDWARE_INVENTORY](docs/HARDWARE_INVENTORY.md) | Measured machines and findings |
| [CONTRACTS_PLAN](docs/CONTRACTS_PLAN.md) | Contract ownership, review findings, change rules |
| [DATASET_AND_LABELLING_PLAN](docs/DATASET_AND_LABELLING_PLAN.md) | Evaluation data, labels, adjudication |

## Supporting artefacts

| Path | Contents |
|---|---|
| [`team_work_packages/`](team_work_packages) | One execution file for each of Jason, Mithun, Darshan and Nahyan |
| [`agents/`](agents) | Rules for AI coding agents |
| [`contracts/`](contracts) | OpenAPI, 13 JSON Schemas, examples, versioning rules |
| [`ADRs/`](ADRs) | 14 decision records |
| [`rtm/RTM.csv`](rtm/RTM.csv) | Machine-readable traceability |
| [`testing/`](testing) | Test catalogue, dataset plan, fixtures, how to run |
| [`diagrams/`](diagrams) | Mermaid sources extracted from the documents |
| [`registers/`](registers) | Sources, hardware, risks, assumptions, consistency matrix |
| [`data/`](data) | Source data for generated files |
| [`tools/`](tools) | Generators, the consistency checker, repository and contract-example checks, hardware collection scripts |
| [`eval/`](eval) | Evaluation dataset manifest, labels, templates, adjudication log |
| [`.github/`](.github) | Pull request and issue templates, CI workflow |

## Changing generated files

`02_FINAL_SRS_V1.md`, `08_TESTING_VALIDATION_AND_RTM.md`, `rtm/`, `testing/TEST_CATALOGUE.md`, `testing/test_catalogue.csv`, `ADRs/`, `contracts/schemas/`, `contracts/examples/`, `diagrams/` and `team_work_packages/` are generated. Edit `data/` or `tools/`, then rebuild:

```bash
pip install pyyaml jsonschema rfc3339-validator
```

```bash
python tools/build_contracts.py && python tools/build_examples.py && python tools/build_artifacts.py && python tools/build_work_packages.py && python tools/extract_diagrams.py && python tools/check_consistency.py
```

## Evidence labels

Confirmed stakeholder requirement, SRS-derived, Clarification from meeting, Sample-derived observation, Technical inference, Proposed improvement, Open question, Approved architecture decision. No item currently holds the last label.
