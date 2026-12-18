# 02 Final Consolidated Software Requirements Specification (SRS V1)

| Field | Value |
|---|---|
| Document ID | TIP-DOC-02 |
| Version | 1.0-draft |
| Status | Proposed. **Not approved by any stakeholder.** Gate 1 is open |
| Date | 2 November 2026 |
| Owner | Project team |
| Purpose | Authoritative requirements, consolidating SRS v0.1, meeting evidence and tender samples |
| Scope | Releases R1, R2, R3 |
| Related documents | 01, 03, 05, 06, 07, 08 |
| Assumptions | Section 11 |
| References | [Source Register](registers/SOURCE_REGISTER.md) |

**Revision history:** 0.1 was the original draft dated 1 October 2026. 1.0-draft, 2 Nov 2026, consolidated rewrite.

## 1. Purpose and scope

This specification defines what the Tender Intelligence Platform must do and how each requirement is verified. It supersedes SRS v0.1 once approved. Original IDs FR-01 to FR-21 and NFR-01 to NFR-09 are preserved; FR-22 onward and NFR-10 onward are new.

**Classification used:** CSR = confirmed stakeholder requirement. SRS = SRS-derived. CLR = clarification from meeting. OBS = sample-derived observation. PIM = proposed improvement. Nothing here is an approved architecture decision unless an ADR says so, and ADRs are currently Proposed.

**Origin references:** R2 mm:ss = `Standard recording 2 - Transcription.pdf`. HN = handwritten notes. RFP p.N = printed page.

## 2. Definitions

| Term | Meaning |
|---|---|
| Tender package | All documents for one tender, including later additions |
| Bid document | GeM summary PDF |
| CDR | Canonical Document Representation |
| Evidence reference | Document version, page, region and verbatim quote |
| Hub | Machine holding the shared system of record |
| Worker | Process doing parsing and AI jobs |
| Intelligence pack | Versioned prompts, rules and model settings |
| Critical item | Money, date, disqualifying condition or mandatory compliance row |
| MAF | Manufacturer's Authorisation Form |
| OSD | Original System/Software Developer (RFP term, treated as OEM) |
| QCBS | Quality and Cost Based Selection |
| RA, RC, RD, NA | Table A response codes: available, customised, to be developed, not available |

## 3. Stakeholders and user roles

Bid Desk, Sales, Pre-Sales, Finance, Commercial, Manager, Administrator, AI Steward, Viewer, and external OEM and Distributor parties. Role details and permissions are in Document 07. **Open:** who operates the product (O-01).

## 4. User journeys

**J1, unknown tender.** Bid desk uploads package, sees extracted eligibility and conflicts within the triage target, checks company evidence, and the manager records go or no-go before the pre-bid date.

**J2, expected tender.** A partner who already knows the tender moves directly to checklist, tasks and compliance, because "make my response really fast" (R2 1:22:38).

**J3, compliance.** Pre-sales uploads brochures, runs mapping, reviews each row beside source pages, gets OEM confirmation by email, and exports the sheet.

**J4, addendum.** Bid desk adds a corrigendum; the system marks affected items stale; reviewers re-check them.

**J5, improvement.** Corrections become feedback; the AI Steward approves a tested pack; results improve on regression.

## 5. Functional requirements

Priorities: Must, Should, Could. Status is Proposed for all. Provisional items depend on missing samples or decisions.

