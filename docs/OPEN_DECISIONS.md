# Open Decisions and Stakeholder Decision Checklist (T-002)

| Field | Value |
|---|---|
| Task | T-002, owner Jason |
| Status | **Meeting not yet held. No stakeholder answer is recorded.** |
| Date | 3 November 2026 |
| Source of questions | `registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md` (O-01 to O-16), Documents 01 to 10 |
| Record answers with | [`decisions/DECISION_RECORD_TEMPLATE.md`](decisions/DECISION_RECORD_TEMPLATE.md), one file per decision |

**Rule:** an item moves to "Confirmed" only with evidence: a signed or emailed answer, or a timestamped meeting line. A team member's belief about what the stakeholder wants is not evidence.

## 1. Already confirmed, with evidence

These are facts we can cite. They are not approvals of the design.

| Fact | Evidence | Used in |
|---|---|---|
| The manager wants processing to happen locally | R2 13:39 | Local-first design, A-06 |
| The stakeholder speaks as a distributor ("a distributor like us") | R2 46:29 | O-01 is still open: who operates the product |
| About 13 weeks from kickoff | R2 1:34:10 | Document 10 schedule |
| The team should collect a varied set of tenders | R2 1:31:12 | Dataset plan |
| One laptop of about Rs 1 to 1.5 lakh is the stakeholder's hardware view | R2 57:44 | Deployment profiles, H-1 |
| Compliance can reach 500 to 600 lines, several thousand for multi-product tenders | R2 1:17:49, R2 52:27 | Scale targets |
| The manager asked for a project plan and an EmbeddingGemma 2 study | `Mail sent by manager.md` | Document 04, deck |
| Team names and split: Team 1 Jason and Mithun; Team 2 Darshan and Nahyan | Project team instruction, 2 November 2026 | All ownership files |

## 2. Checklist for the stakeholder decision meeting

Ask in this order: the first five block Gate 1. For each item, record the answer, who gave it and the evidence. If the answer is "not decided", record that, with a date to decide.

| # | ID | Question | Why it matters | Default if unanswered | Gate |
|---|---|---|---|---|---|
| 1 | O-01 | Who operates the product: the partner, the distributor, or both? | Tenancy, roles, data separation | Single organisation per install (ADR-014) | 1 |
| 2 | O-02 | Is the 41-requirement R1 scope right for about 90 days? | Plan and cut line | Apply the cut line in Document 01 | 1 |
| 3 | O-03 | Are the proposed quality targets acceptable (NFR-01, NFR-02)? | Release gates | Targets stay "proposed"; no release claim against them | 1 |
| 4 | O-04 | Which document wins when GeM and the RFP disagree? Can you share the BoB addendum on MSE turnover relaxation? | Reconciliation rules | Show both values; never resolve automatically | 1 |
| 5 | O-05 | Can you share completed past bids and sample company documents? | Ground truth for compliance | Synthetic company evidence only (FX-10) | 1 |
| 6 | O-09 | Which tender types matter first: goods, software, services, which buyers? | Dataset composition | BFSI software only, which is a known gap | 1 |
| 7 | O-10 | How often do you receive scanned tenders? | OCR depth | Assume some; keep OCR in R1 | 1 |
| 8 | O-13 | Hours per week per person, and the kickoff date? | Schedule | Weeks counted from an unknown kickoff | 1 |
| 9 | O-16 | Where does "90 to 95% automation" come from? | SRS traceability | Not used as a target | 1 |
| 10 | O-06 | Which machine is the hub, and which deployment profile? | Deployment | Team profile, hub undecided | 2 |
| 11 | O-07 | What are the real approval steps? Is login mandatory? | Workflow | Login on; Manager approves go/no-go | 2 |
| 12 | O-08 | Is any cloud LLM ever allowed? | AI path | No cloud | 3 |
| 13 | O-11 | What are the retention rules for tenders and company documents? | Data policy | Keep until deleted by an administrator | 2 |
| 14 | O-15 | Who supports the product after delivery? | Operations | Unassigned | 7 |

**Internal items for the team, not the stakeholder:**

| ID | Question | Owner | Gate |
|---|---|---|---|
| O-12 | Exact hardware per member | Mithun, with all (T-001) | 1 |
| O-14 | Git host and CI service | Mithun | 4 |
| INT-01 | Delete or keep the nested copy `tender-platform-docs/tender-platform-docs/` (contains an outdated file `METHON_WORK_PACKAGE.md`); rebuild `tender-platform-docs.zip` afterwards | Mithun | 1 |
| INT-02 | Should this documentation repository become the code monorepo, with code under `apps/` and `intelligence/`? | Mithun, Darshan | 4 |
| INT-03 | **Schedule conflict.** Document 10 says P1 delivers "E-01 to E-07 reports" for Gate 3, but schedules T-208 (E-06, E-07) in weeks 6-8, after P1 ends in week 3. Options: (a) run E-06 and E-07 early in P1; (b) split Gate 3 into 3a (E-01 to E-05) and 3b (E-06, E-07, by week 8), with ADR-011 staying provisional until 3b; (c) keep the schedule and accept Gate 3 cannot close before week 8. Not decided; the schedule is unchanged | Nahyan, with all | 3 |
| INT-04 | E-04 and the second part of E-05 need human requirement labels (T-005), which do not exist. Decide whether Gate 3 can close on runtime and proxy measurements, or waits for labels | Nahyan, Darshan | 3 |
| INT-05 | **Single developer.** The project now has one implementation owner. Replace two-team rules (cross-team review, two contract approvers, parallel phases) with: self-review checklist, a decision record per contract change, sequential phases as in `docs/SINGLE_DEVELOPER_PLAN.md`. Not decided | Implementation owner | 4 |

## 3. Unresolved decisions (current state)

| ID | Status | Recorded decision |
|---|---|---|
| O-01 to O-16 | Open | None |
| INT-01 to INT-05 | Open | None |
| Contract findings CR-1 to CR-15 | Open | None; contract v1 not frozen |
| Gates 1 to 7 | Open or not started | None approved |

## 4. After the meeting

1. Create `docs/decisions/D-NNN-<slug>.md` from the template for every answer, including "not decided".
2. Update the row above with the decision file name.
3. Update `registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md`; do not delete the question, mark it answered.
4. If an answer changes a requirement, change `data/requirements.yaml`, rebuild, and keep the requirement ID.
