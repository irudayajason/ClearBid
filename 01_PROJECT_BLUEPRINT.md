# 01 Project Blueprint and Product Vision

| Field | Value |
|---|---|
| Document ID | TIP-DOC-01 |
| Version | 0.1 |
| Status | Proposed, awaiting Gate 1 and Gate 2 review. No stakeholder approval has happened. |
| Date | 2 November 2026 |
| Owner | Project team (Jason, Mithun, Darshan, Nahyan) |
| Purpose | Master description of the product, its scope, release plan and strategy |
| Scope | Whole product. Details live in Documents 02 to 10 |
| Related documents | All documents in this repository; see [README](README.md) |
| Assumptions | See section 12 and [the assumptions register](registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md) |
| References | [Source Register](registers/SOURCE_REGISTER.md) |

**Revision history:** 0.1, 2 Nov 2026, first consolidated draft.

## 1. Executive summary

We will build a local-first **Tender Intelligence Platform** that helps a bid team decide quickly whether to bid, then prepare a complete, evidence-backed response without missing a condition.

The core promise is honest assistance. Every AI claim links to its source page, unknowns are labelled as unknown, and a person makes every critical decision. The stakeholder's stated target is "90% accuracy with at 20% of the time" (R2 1:30:45), with a working product at about 90 days (R2 1:34:10).

The recommended design is one shared server (the **hub**) that holds all data, reached from any laptop by browser, plus one or more **AI workers** that can run on a GPU laptop. It is a modular monolith, not microservices.

**Decisions we need from the stakeholder first:** who the customer is, the release scope, measurable accuracy targets, and access to real completed bids. Section 16 lists them.

## 2. Business problem

Partners responding to public tenders read hundreds of pages, across several documents, where one missed condition can void the bid (R2 00:01). Coordination runs on email and folders, deadlines are tight, and OEM pricing can arrive two hours before closing (R2 17:55).

## 3. Existing process and pain points

| Stage | Today | Pain |
|---|---|---|
| Find and read | One or more people read the package | 200+ pages; requirements scattered |
| Eligibility | Manual checklist | Conditions outside the main section get missed |
| Go/no-go | Experience-based | Slow; pre-bid chance may pass |
| Pre-bid | Queries by mail or Teams | Tight fixed date |
| Compliance | 90 to 600 rows mapped by hand (R2 1:17:49) | Longest pre-sales task |
| Annexures | PDF to Word, reformat, rename | Formatting loss; wrong names |
| Coordination | Email, folders, phone | No shared status |
| Submission | Sign, zip, upload | Last-minute panic; portal slowness |

## 4. Proposed solution

One tender workspace where a bid team can:

1. Upload the tender package and later addenda.
2. See extracted requirements, each linked to its source page.
3. See conflicts between documents, such as differing MSE turnover values.
4. Compare eligibility against the company's own evidence.
5. Get a go/no-go brief, then record the human decision.
6. Map compliance rows to product documents with file and page references.
7. Assign work, and track what is done and pending.
8. Export the compliance sheet in the tender's own format.

## 5. Users and stakeholders

| Role | Interest |
|---|---|
| Bid Desk / single point of contact | Owns the tender and coordinates (R2 35:38) |
| Sales | Owns the opportunity and revenue |
| Technical / Pre-Sales | Compliance mapping and evidence |
| Finance, Commercial, Operations | Company documents, EMD, pricing |
| Manager | Review and go/no-go |
| Administrator | Users and configuration |
| AI Steward (new) | Approves prompts, packs and evaluation sets |
| OEM (external) | MAF, compliance sign-off, pricing; stays on email in R1 |
| Distributor (external) | Stakeholder's organisation: "a distributor like us" (R2 46:29). Operator role is an open question |

## 6. Product goals

| ID | Goal | Measure (provisional, see Document 02) |
|---|---|---|
| G1 | No silent misses | Mandatory-requirement recall at least 0.95 before review |
| G2 | Trustworthy claims | 100% of AI claims carry a verified source |
| G3 | Faster decisions | Triage brief within 30 minutes |
| G4 | Less effort | Reviewing takes at most 20% of manual time |
| G5 | Low cost | No mandatory paid service |
| G6 | Improves over time | A corrected error class does not recur on regression |

## 7. End-to-end capabilities

Mapped to your 23 capabilities: 1 to 19 and 23 are in R1 with bounded depth; 20 (automation) is in R2; 21 and 22 start in R1 by capturing data, and mature in R2 and R3. BOM depth stays provisional until a goods tender is supplied.

## 8. System boundaries

**Inside:** tender package analysis, company and product evidence, review, tasks, tracking, exports.

**Outside:** bid submission, portal login, e-signature, reverse auction participation (R2 05:30), payment or EMD execution, legal advice. Email is sent by people, not the system, in R1.

## 9. Scope and exclusions

The rule for R1: the product must complete one real tender from upload to reviewed compliance export. Features that do not serve that path move later.

## 10. Release strategy

| Release | Theme | Contents | Justification |
|---|---|---|---|
| R0 | Feasibility gate | Parser, OCR, model benchmarks; labelled dataset | Three highest risks must be tested first |
| R1 (about 90 days) | Bid Analysis Workspace | FR-01 to FR-32, FR-37 to FR-43, FR-45, FR-50 | Stakeholder's three core outcomes plus tracker |
| R2 | Response Preparation | FR-33 to FR-36, FR-44, FR-48 | Value depends on verified R1 data |
| R3 | Compounding Intelligence | FR-46, FR-47, FR-49 | Needs a corpus and approvals |

**Cut line if R1 slips (in order):** FR-41, FR-37, FR-29 advanced scenarios, FR-08 depth. FR-05, FR-14, FR-15, FR-16 and FR-28 are never cut.

## 11. Success metrics

Requirements are defined with measurement methods in Document 02. Quality targets are **proposed** and need stakeholder agreement.

## 12. Major constraints

- Four students, using AI coding agents, with about 90 days.
- Open-source first; no mandatory paid API.
- Modest hardware. Verified on Darshan's laptop: RTX 4050 with 6 GB VRAM, 16 GB RAM. Others are not yet inventoried.
- Tender and pricing data stays on company-controlled machines (R2 13:39).
- The sample set is narrow; see the Source Register.

## 13. Design principles

1. Evidence or abstain. No source, no claim.
2. Deterministic first. Use code for anything computable; use LLMs for meaning.
3. Exhaustive extraction, retrieval for evidence. RAG can skip conditions, so it never drives extraction.
4. Humans decide; the system never advances a critical state alone.
5. Immutable sources and append-only history.
6. Replaceable components behind adapters.
7. Contract first between teams.
8. Measured, not claimed.

## 14. High-level architecture summary

```mermaid
flowchart LR
  U[Users on laptops<br/>browser] --> H
  subgraph H[Hub: one always-on machine]
    W[Web app] --> A[API modular monolith]
    A --> D[(PostgreSQL + pgvector)]
    A --> F[(Document store)]
  end
  G[AI worker<br/>GPU laptop or hub] -->|pulls jobs over HTTPS| A
  G --> L[Local LLM runtime]
```

The worker connects out to the hub, so a laptop can join or leave at any time. Jobs simply wait. The same stack also runs on one laptop, matching "it has to work on a laptop" (R2 57:44).

## 15. Expected end product

A browser application with a tender tracker, requirement and conflict views, a side-by-side evidence viewer, company and product libraries, compliance review, task board, go/no-go brief and exports; a Docker Compose installer; backup and restore procedures; and an evaluation suite proving its quality.

## 16. Key risks and decisions needed

| # | Item | Why it matters |
|---|---|---|
| 1 | Local model recall on available hardware | Decides deployment and cost |
| 2 | Row-accurate table parsing | All compliance depends on it |
| 3 | Sample bias | Only two BFSI software tenders; no goods tender |
| 4 | R1 scope for four people | 41 requirements in about 90 days is aggressive |
| 5 | Customer and operator identity | Partner, distributor, or both |
| 6 | Source precedence | GeM vs RFP conflicts have no rule |
| 7 | Ground truth | No completed bids yet |

The full list is in the [risk register](registers/RISK_REGISTER.md).

## 17. Development strategy

Risk-first iterations: prove the risky parts in R0, build one vertical slice early, then widen. Team 1 builds the platform against mock workers. Team 2 builds intelligence against fixtures. Integration happens at each milestone, not at the end. Document 10 holds the plan.

## 18. Relationship to the other documents

| Document | Answers |
|---|---|
| 02 SRS | What must it do, and how is that measured? |
| 03 Architecture | How is it structured? |
| 04 Technology | Which tools, and why? |
| 05 AI design | How does the intelligence work? |
| 06 Data and API | What are the shared contracts? |
| 07 Workflow | Who does what, in which state? |
| 08 Testing | How do we prove it? |
| 09 Security and operations | How is it protected and run? |
| 10 Roadmap | Who builds what, in which order? |
