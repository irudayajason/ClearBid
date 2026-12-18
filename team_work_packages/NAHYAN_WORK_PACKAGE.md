# NAHYAN WORK PACKAGE

Status: Proposed, pending Gate 6. Team: Team 2: Document Intelligence and AI Engineering.

**"If I identify myself as Jason, Mithun, Darshan or Nahyan, use only my assigned work package as the implementation ownership baseline. Do not take over another member's assigned scope or modify shared contracts without review and approval."**

## 1. Objective

Deliver an evidence-grounded, abstaining extraction and compliance engine, with measured quality and a safe improvement loop.

## 2. Module ownership

- intelligence/aiengine: LLM client, extract, reconcile, rules, retrieval, compliance, evidence, packs
- eval/ harness and ground truth
- Model benchmarks
- Intelligence packs

## 3. Features to implement

| ID | Feature | Priority | Release | Acceptance criteria | Tests |
|---|---|---|---|---|---|
| FR-05 | Eligibility Extraction | Must | R1 | Recall on the labelled eligibility set meets NFR-02, including hidden items at RFP pp.17, 50 and 73 | TC-FR-05-P, TC-FR-05-N |
| FR-06 | Eligibility Evidence | Must | R1 | Each Annexure 02 row carries its stated proof type | TC-FR-06-P, TC-FR-06-N |
| FR-07 | EMD Extraction | Must | R1 | Rs 1 Crore and Rs 6,20,000 are exact; the EMD form conflict in the BoB package is flagged | TC-FR-07-P, TC-FR-07-N |
| FR-09 | Scope Extraction | Must | R1 | Sampled Annexure 12 obligations are found at the agreed recall | TC-FR-09-P, TC-FR-09-N |
| FR-10 | Technical Requirement Extraction | Must | R1 | Thresholds at RFP pp.106, 132, 135, 143 are exact | TC-FR-10-P, TC-FR-10-N |
| FR-11 | Commercial Requirement Extraction | Must | R1 | Payment splits, PBG 5% and penalty cap match ground truth | TC-FR-11-P, TC-FR-11-N |
| FR-14 | Compliance Mapping | Must | R1 | False-compliant rate meets NFR-11 on the labelled set | TC-FR-14-P, TC-FR-14-N |
| FR-15 | Evidence Mapping | Must | R1 | Every compliant result has at least one verified quote | TC-FR-15-P, TC-FR-15-N |
| FR-24 | Conflict Detection | Must | R1 | The MSE turnover and bid-validity conflicts are detected | TC-FR-24-P, TC-FR-24-N |
| FR-27 | Eligibility Self-Assessment | Must | R1 | Turnover and age checks are exact; absent PO yields data_not_found | TC-FR-27-P, TC-FR-27-N |
| FR-29 | Scoring and QCBS Calculation | Should | R1 | Reproduces the RFP p.35 example: 83.3, 92.2 and 97.3 | TC-FR-29-P, TC-FR-29-N |
| FR-34 | Annexure Auto-Fill | Should | R2 | Annexure 07 fields fill from verified data and blanks stay marked | TC-FR-34-P, TC-FR-34-N |
| FR-35 | Pre-Bid Query Drafts | Should | R2 | Exports Annexure 09 format with page and clause references | TC-FR-35-P, TC-FR-35-N |
| FR-44 | Evaluation Dataset Promotion | Should | R2 | A promoted case runs in the next regression | TC-FR-44-P, TC-FR-44-N |
| FR-45 | Intelligence Pack Versioning | Must | R1 | Rollback restores the previous behaviour on a fixed fixture | TC-FR-45-P, TC-FR-45-N |
| FR-46 | Historical Clause Memory | Could | R3 | A repeated clause improves recall without cross-organisation retrieval | TC-FR-46-P, TC-FR-46-N |

**Quality attributes you own:**

| ID | Attribute | Target (proposed) |
|---|---|---|
| NFR-01 | Accuracy | Critical numeric and date fields: 100% exact after review; at least 98% before review. F1 at least 0.90 by category. |
| NFR-02 | Completeness | Recall of mandatory and disqualifying requirements at least 0.95 before review; page coverage report shows 100% of pages accounted for. |
| NFR-04 | Cost Efficiency | Core function has zero mandatory paid API; cost per tender recorded and under Rs 100 in energy-only local mode (provisional). |
| NFR-10 | Evidence Integrity | 100% of displayed AI claims have a verified source quote; evidence precision at least 0.90. |
| NFR-11 | Safe Abstention | False-compliant rate at most 1% on mandatory items; unsupported-answer rate at most 1%. |
| NFR-17 | Reproducibility | Each run records parser, model, pack and config; re-run on the same inputs gives the same schema-valid fields at seed-fixed settings. |

## 4. Not owned

- PDF parsing, OCR and worker runtime (Darshan)
- Application UI or API (Team 1)
- Deterministic GeM and table extractors (Darshan)

## 5. Contracts and module boundaries

- **Inputs:** CDR; company and product evidence; verified feedback
- **Outputs:** extracted-requirement, conflict-record, compliance-result, run-manifest, evaluation reports
- **Allowed paths:** `intelligence/aiengine/`, `eval/`, `packs/`, `fixtures/golden/requirements/`, `fixtures/golden/compliance/`
- **Read-only unless reviewed:** `contracts/`, `ADRs/`, the numbered documents, other members' paths

## 6. Dependencies

Golden CDR from Darshan (fixtures available early)

## 7. What you can build immediately

CLI: tip-intel extract cdr.json --out req.json. Fake LLM client returns canned outputs for tests.

## 8. Must be coordinated

Requirement fields with Jason and Mithun; CDR needs with Darshan; pack registry with Mithun

## 9. Phases

P1 E-03 to E-07, P3 validation chain, P4 extractors and reconcile, P5 retrieval and compliance, P7 packs

## 10. Ordered tasks

| Task | Title | Week | Size | Requirements | Depends on |
|---|---|---|---|---|---|
| T-004 | Contracts v1 reviewed; examples | 1-2 | M | NFR-13 |  |
| T-005 | Collect tenders; label ground truth | 1-4 | L | NFR-01, NFR-02 |  |
| T-201 | LLM client and adapters | 1-2 | S | NFR-13 |  |
| T-202 | Evaluation harness | 2-3 | M | NFR-01 | T-005 |
| T-203 | E-03 model benchmark | 2-3 | M | NFR-03 | T-001 |
| T-204 | E-04, E-05 extraction benchmarks | 3-4 | M | NFR-02 | T-202, T-203 |
| T-205 | Validation chain and metadata fallback | 4-5 | M | FR-15 | T-105 |
| T-206 | Category extractors | 5-7 | L | FR-05, FR-06, FR-07, FR-09, FR-10, FR-11 | T-205 |
| T-207 | Reconciliation | 6-7 | M | FR-24 | T-206 |
| T-208 | E-06, E-07 index and retrieval | 6-8 | M | FR-14 | T-202 |
| T-209 | Compliance engine, evidence | 8-10 | L | FR-14, FR-15 | T-208 |
| T-210 | Eligibility rules | 7-8 | M | FR-27 | T-206 |
| T-211 | Scoring calculators | 8-9 | M | FR-29 | T-206 |
| T-212 | Intelligence packs | 10-11 | M | FR-45 | T-202 |

## 11. Decisions already made

Exhaustive extraction, hybrid retrieval, computed confidence, verified quotes (ADR-009 to ADR-012, provisional). These are Proposed ADRs, so follow them unless a reviewed ADR changes them.

## 12. Decisions needing approval

Final models; targets (O-03); cloud option (O-08)

## 13. Acceptance criteria for this package

- Mandatory recall measured and at target, or honestly reported
- No claim displayed without verified quote
- 200 CC vs 2000 CC never compliant
- Empty evidence yields insufficient_evidence
- MSE conflict detected with no winner
- QCBS example reproduces 83.3, 92.2, 97.3
- Rollback restores prior pack behaviour

## 14. Unit tests

- Quote verification
- Number check
- Unit conversion
- QCBS and NPV
- Fusion ranking
- Confidence bands

## 15. Integration tests

- CDR to requirements pipeline with fake LLM
- Real model smoke test
- Regression gate blocks a worse pack

## 16. Test fixtures

FX-03, FX-04, FX-08 to FX-13; see `testing/FIXTURES.md`.

## 17. Performance criteria

Tokens per second, VRAM, RAM and total time per document recorded in manifests

## 18. Expected artifacts

Engine package, evaluation reports, packs, ground truth

## 19. Git and pull requests

Branch `nahyan/<task-id>-<slug>` from `main`. Keep pull requests small. Include requirement IDs, test evidence and any RTM effect. One review is needed; shared interfaces need a reviewer from the other team.

## 20. Documentation

Model card notes, prompt changelog, evaluation report; update Document 08 evidence and any affected ADR.

## 21. Definition of Done

Use Document 10, section 3. A feature that only works on your laptop is not done.

## 22. Final demonstration

Run extraction on the BoB package, show requirements with quotes, the MSE conflict, compliance with evidence and abstention, then the evaluation report and pack rollback.

## 23. For your AI coding agent

Read `agents/AGENT_PROJECT_CONTEXT.md`, then the other agent rules, then this file. Stop and ask a human before changing anything outside your allowed paths.
