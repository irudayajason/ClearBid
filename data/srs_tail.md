
## 7. Business rules

| ID | Rule | Origin |
|---|---|---|
| BR-01 | A failed mandatory requirement can make a bid ineligible | R2 52:27; RFP p.20 |
| BR-02 | Tender-specific rules override defaults; EMD, MSE and scoring are read per tender | R2 1:09:13 |
| BR-03 | The newest valid document version governs, subject to human confirmation | R2 26:05 |
| BR-04 | Conflicts are never auto-resolved | OBS |
| BR-05 | Evidence must be real and normally public for product claims | R2 54:08 |
| BR-06 | OEM confirmation is proved by the OEM's own email | R2 1:02:53 |
| BR-07 | Annexure names must exactly match tender names | R2 1:28:25 |
| BR-08 | Above-specification products can comply; the tender's rule still applies | R2 42:21 |
| BR-09 | Dates default to the RFP date only where the tender says so, as RFP p.79 does | OBS |
| BR-10 | The system makes no bid submission, signature or payment | R2 05:30 |
| BR-11 | Unverified AI output is never training or ground-truth data | Master prompt |
| BR-12 | Hindi may be ignored by default, but extraction warns when non-English text carries data | R2 01:22; GEM-BOB p.3 |

## 8. Data requirements

Entities and retention are in Document 06. Requirements stay linked to document version and run. Originals are immutable. Corrections preserve original values.

## 9. Error scenarios

| ID | Scenario | Required behaviour |
|---|---|---|
| ERR-01 | Unsupported or corrupt file | Reject with reason; continue others |
| ERR-02 | Worker lost mid-job | Lease expires; job resumes |
| ERR-03 | LLM out of memory | Retry within limits; show failure honestly |
| ERR-04 | Model output invalid | Repair once; drop and report |
| ERR-05 | Quote not found | Remove claim; flag item |
| ERR-06 | Concurrent review | 409 with both values |
| ERR-07 | Addendum after approval | Items become stale |
| ERR-08 | Deadline passed | Warn; keep work |
| ERR-09 | Audit write fails | Roll back action |
| ERR-10 | Disk full | Fail upload clearly; alert admin |

## 10. Quality, security, performance and workflow expectations

Quality targets are NFR-01, NFR-02, NFR-10 and NFR-11. Security is NFR-07 and Document 09. Performance is NFR-03 and NFR-05. Workflow state machines in Document 07 are normative. Document handling rules are in Document 05, Part A.

**Targets are proposals.** The stakeholder stated "90% accuracy" and "20% of the time" (R2 1:30:45) but did not define metrics. SRS v0.1's "90 to 95% automation" has no source in the supplied transcripts and is not carried forward as a requirement.

## 11. Assumptions and dependencies

See the [assumptions register](registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md). Key ones: a shared hub machine exists; partners accept local AI quality; stakeholder supplies 20 to 30 more tenders (R2 1:33:22) and product documents.

## 12. Out of scope

Automated portal login or submission, e-signature, reverse-auction handling, payment execution, legal advice, vendor rating, and Hindi or regional-language analysis (R1).

## 13. Version boundaries

| Release | Requirements |
|---|---|
| R1 | {R1} |
| R2 | {R2} |
| R3 | {R3} |

## 14. Provisional requirements needing approval

| Item | Why |
|---|---|
| FR-08 acceptance | No goods tender supplied |
| FR-13 to FR-15 acceptance | No product documents supplied |
| FR-25, FR-45 | New proposals not raised with the stakeholder |
| All numeric NFR targets | Proposed by the team |
| R1 scope size | 41 requirements may exceed capacity |
| Mandatory login | Meeting was ambiguous |
