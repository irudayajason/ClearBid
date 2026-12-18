# Implementation Baseline (P0)

| Field | Value |
|---|---|
| Baseline ID | BL-0.1 |
| Status | **Proposed. Not approved by the stakeholder or by the team. Gate 1 is open.** |
| Date | 3 November 2026 |
| Phase | P0 Baseline, week 1 of Document 10 |
| Owner | All four members |

This file pins what the team will build against when P1 and P2 start. It does not approve it. Any change after Gate 1 goes through a decision record or an ADR.

## 1. Baseline documents

SHA-256 prefixes taken on 3 November 2026. A different hash means the document changed after this baseline.

| Document | Version | SHA-256 (first 16) | Status |
|---|---|---|---|
| 01 Project Blueprint | 0.1 | 47fb8b2d4ce94fa4 | Proposed |
| 02 Final SRS V1 | 1.0-draft | d3f75e5e842dbfd4 | Proposed; stakeholder review pending |
| 03 Architecture and Design | 0.1 | c4d8d08c0ee26680 | Proposed, Gate 2 open |
| 04 Technology Stack | 0.1 | 1a8e7d25c78949fd | Proposed, Gate 3 open; no benchmark run |
| 05 AI and Document Intelligence | 0.1 | b09cfa6feb55f12c | Proposed |
| 06 Database and API | 0.1 | 19d6e9734969fc62 | Proposed, Gate 4 open |
| 07 Workflow | 0.1 | e59ff123466837ae | Proposed |
| 08 Testing and RTM | 0.1 | 7f99915aae170769 | Proposed, Gate 5 open |
| 09 Security and Operations | 0.1 | e0eaa10b6c4e7d50 | Proposed |
| 10 Roadmap | 0.1 | c20957b774c91e28 | Proposed, Gate 6 open |
| `contracts/openapi.yaml` | 1.0.0 | e7f00b880c7f8ce3 | Proposed |
| `data/requirements.yaml` | n/a | 5de1c7d5d1dc9761 | Source of 02 and the RTM |
| `rtm/RTM.csv` | generated | 24f92177726d2b04 | Generated |

## 2. Scope pinned

| Item | Value |
|---|---|
| Requirements | 50 functional, 17 non-functional; IDs preserved from SRS v0 (FR-01 to FR-21, NFR-01 to NFR-09 kept) |
| R1 | 41 functional requirements, about 90 days (O-02 open) |
| R2, R3 | 6 and 3 functional requirements |
| Tasks | Document 10 task catalogue |
| Milestones | M0 week 3, M1 week 5, M2 week 7, M3 week 10, M4 week 11, RC week 12, R1 week 13 |
| Architecture | Modular monolith hub with pull-based workers (ADR-001, ADR-002), proposed |
| Stack | Document 04 choices. "Final" in that document means the authors' recommendation, not approval. Parser, OCR, models and embeddings stay provisional until E-01 to E-07 |

## 3. Assumptions in force

A-01 to A-09 in `registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md`, unchanged. Added in P0:

| Assumption | Source | If false |
|---|---|---|
| Darshan's machine is the only measured GPU machine | `docs/HARDWARE_INVENTORY.md` | Re-plan E-03 when others report |
| Workers run Python 3.13, not the 3.14 installed on Darshan's machine | Document 04; H-2 | Dependency failures in P1 |
| The BoB package and the SIDBI GeM bid are the only ground truth sources until O-05 and O-09 are answered | `eval/manifest.yaml` | Dataset widens |

## 4. Missing inputs

| Input | Needed for | Owner | Asked in |
|---|---|---|---|
| Hardware of Jason, Mithun, Nahyan | E-03 allocation, hub choice | Each person | T-001 |
| Stakeholder answers O-01 to O-05, O-09, O-10, O-13, O-16 | Gate 1 | Jason | T-002 |
| BoB addendum, SIDBI RFP, goods tenders, scanned tenders | Dataset, OCR scope | Stakeholder | O-04, O-09, O-10 |
| Completed bids, company and product documents | Compliance ground truth | Stakeholder | O-05 |
| Git host and CI service | Branch protection, CI | Mithun | O-14 |
| Decision on the nested duplicate folder | Clean archive | Mithun | INT-01 |

## 5. What P0 does not include

No application code, no database, no model downloads, no benchmark, no schema change. These start in P1 and P2 after the Gate 1 review.
