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


### FR-01 Tender Package Intake

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-01; R2 26:05; MAIL; RFP p.2 |
| Classification | Clarification from meeting |
| Actor | Bid Desk |
| Preconditions | User holds tender.edit permission |
| Expected behaviour | Create a tender case and accept one or more files of type PDF, DOCX, XLSX, ZIP; classify each as bid document, RFP, annexure, pre-bid reply, corrigendum/addendum or other. |
| Inputs | Files, tender reference (optional) |
| Outputs | Tender case with typed documents and SHA-256 hashes |
| Exceptional scenarios | Unsupported, corrupt, password-protected or duplicate file is rejected with a reason; other files in the batch still succeed |
| Acceptance criteria | A 4-file package including the 214-page RFP uploads; each file is stored with hash and type; a corrupt PDF is rejected without losing the others |
| Related tests | TC-FR-01-P, TC-FR-01-N |
| Dependencies | None |

### FR-02 Document Processing

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-02; R2 54:58 |
| Classification | SRS-derived |
| Actor | Worker |
| Preconditions | Document stored |
| Expected behaviour | Parse text, tables, multi-page tables, images and annexures into the Canonical Document Representation (CDR). |
| Inputs | Document version |
| Outputs | CDR v1 JSON |
| Exceptional scenarios | Parser failure produces a failed job with a stable error code; a page-level failure keeps the other pages and marks the gap |
| Acceptance criteria | All 318 sample pages produce a schema-valid CDR or an explicit page-level failure |
| Related tests | TC-FR-02-P, TC-FR-02-N |
| Dependencies | FR-01 |

### FR-03 Document Structure Preservation

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-03; R2 1:16:13 |
| Classification | SRS-derived |
| Actor | Worker |
| Preconditions | Parsing running |
| Expected behaviour | Remove repeated headers and footers, merge table continuations across pages, retain section paths and reading order. |
| Inputs | Parser output |
| Outputs | Merged tables and section tree in CDR |
| Exceptional scenarios | Low-confidence merge is flagged, not silently applied |
| Acceptance criteria | RFP Table A yields 90 question rows with correct numbers; RFP criteria table yields 7 rows with marks summing to 100 |
| Related tests | TC-FR-03-P, TC-FR-03-N |
| Dependencies | FR-02 |

### FR-04 Tender Metadata Extraction

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-04; R2 1:08:19 |
| Classification | SRS-derived |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Extract organisation, title, reference, dates, contract period, estimated value, bid validity and EMD; report stated-absent fields as not_stated. |
| Inputs | CDR |
| Outputs | Metadata requirement records with evidence |
| Exceptional scenarios | Absent field returns not_stated, never a guess |
| Acceptance criteria | All metadata fields of GEM-BOB and GEM-SIDBI match ground truth; estimated value is not_stated in both |
| Related tests | TC-FR-04-P, TC-FR-04-N |
| Dependencies | FR-02 |

### FR-05 Eligibility Extraction

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-05; R2 31:26 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Scan the entire package and consolidate eligibility conditions, including those outside the primary section. |
| Inputs | CDR set |
| Outputs | Eligibility requirements with evidence |
| Exceptional scenarios | Chunk failure marks coverage incomplete |
| Acceptance criteria | Recall on the labelled eligibility set meets NFR-02, including hidden items at RFP pp.17, 50 and 73 |
| Related tests | TC-FR-05-P, TC-FR-05-N |
| Dependencies | FR-02, FR-22 |

### FR-06 Eligibility Evidence

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-06; R2 9:17 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | FR-05 output |
| Expected behaviour | Identify the proof document required for each eligibility condition. |
| Inputs | Eligibility requirements |
| Outputs | proof_required list |
| Exceptional scenarios | No stated proof is recorded as not_stated |
| Acceptance criteria | Each Annexure 02 row carries its stated proof type |
| Related tests | TC-FR-06-P, TC-FR-06-N |
| Dependencies | FR-05 |

### FR-07 EMD Extraction

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-07; R2 50:56; RFP p.49 |
| Classification | SRS-derived |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Extract EMD need, amount, form, validity, exemption and evidence; normalise amounts to INR. |
| Inputs | CDR set |
| Outputs | EMD record |
| Exceptional scenarios | Conflicting forms raise a conflict record |
| Acceptance criteria | Rs 1 Crore and Rs 6,20,000 are exact; the EMD form conflict in the BoB package is flagged |
| Related tests | TC-FR-07-P, TC-FR-07-N |
| Dependencies | FR-04, FR-24 |

### FR-08 BOM Extraction

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R1 |
| Origin | SRS FR-08; R2 52:27 |
| Classification | SRS-derived |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Extract items, quantities and units; treat lump-sum tenders explicitly and use commercial line items as the BOM. |
| Inputs | CDR set |
| Outputs | BOM lines |
| Exceptional scenarios | Lump-sum tender returns quantity_basis=lumpsum |
| Acceptance criteria | BoB Annexure 15 line items extracted; goods-tender acceptance deferred until a goods sample exists (provisional) |
| Related tests | TC-FR-08-P, TC-FR-08-N |
| Dependencies | FR-03 |

### FR-09 Scope Extraction

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-09; R2 1:13:32 |
| Classification | SRS-derived |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Extract Scope of Work obligations as requirements with evidence. |
| Inputs | CDR set |
| Outputs | Scope requirements |
| Exceptional scenarios | Coverage gaps are reported |
| Acceptance criteria | Sampled Annexure 12 obligations are found at the agreed recall |
| Related tests | TC-FR-09-P, TC-FR-09-N |
| Dependencies | FR-02 |

### FR-10 Technical Requirement Extraction

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-10; R2 1:16:43 |
| Classification | SRS-derived |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Extract technical specifications, numeric thresholds and mandatory or preferred modality. |
| Inputs | CDR set |
| Outputs | Technical requirements |
| Exceptional scenarios | Unclear modality is set to unknown and needs review |
| Acceptance criteria | Thresholds at RFP pp.106, 132, 135, 143 are exact |
| Related tests | TC-FR-10-P, TC-FR-10-N |
| Dependencies | FR-03 |

### FR-11 Commercial Requirement Extraction

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-11; RFP pp.11-16 |
| Classification | SRS-derived |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Extract payment, penalty, PBG, validity, delivery, warranty and contract terms. |
| Inputs | CDR set |
| Outputs | Commercial requirements |
| Exceptional scenarios | Conflicts raise conflict records |
| Acceptance criteria | Payment splits, PBG 5% and penalty cap match ground truth |
| Related tests | TC-FR-11-P, TC-FR-11-N |
| Dependencies | FR-03, FR-24 |

### FR-12 Compliance Item Generation

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-12; R2 1:18:04 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | Requirements exist |
| Expected behaviour | Create one compliance item per requirement, preserving the tender's own table, row order and response code scheme. |
| Inputs | Requirements |
| Outputs | Compliance items |
| Exceptional scenarios | Unknown response scheme uses the default and is flagged |
| Acceptance criteria | Table A yields 90 items with RA/RC/RD/NA codes in tender order |
| Related tests | TC-FR-12-P, TC-FR-12-N |
| Dependencies | FR-03, FR-10 |

### FR-13 Product Document Upload

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-13; R2 1:19:03 |
| Classification | SRS-derived |
| Actor | Pre-Sales |
| Preconditions | Product exists |
| Expected behaviour | Upload brochures, datasheets, manuals and certificates; store source URL for public documents. |
| Inputs | Files, optional URL |
| Outputs | Indexed product documents |
| Exceptional scenarios | Same as FR-01 rejection rules |
| Acceptance criteria | A datasheet is searchable by page after processing |
| Related tests | TC-FR-13-P, TC-FR-13-N |
| Dependencies | FR-02 |

### FR-14 Compliance Mapping

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-14; R2 1:18:13 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | Items and evidence documents exist |
| Expected behaviour | Evaluate each item against selected documents and propose compliant, partially_compliant, non_compliant, insufficient_evidence or not_applicable. |
| Inputs | Compliance items, document set |
| Outputs | Compliance results |
| Exceptional scenarios | No supporting passage yields insufficient_evidence, never compliant |
| Acceptance criteria | False-compliant rate meets NFR-11 on the labelled set |
| Related tests | TC-FR-14-P, TC-FR-14-N, TC-AI-01, TC-AI-02 |
| Dependencies | FR-12, FR-13, FR-15 |

### FR-15 Evidence Mapping

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-15; R2 54:08; R2 1:18:28 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | FR-14 running |
| Expected behaviour | Attach document, page, region and verbatim quote; allow many evidence items per result. |
| Inputs | Passages |
| Outputs | Evidence references |
| Exceptional scenarios | A quote not found in source removes the claim and flags the item |
| Acceptance criteria | Every compliant result has at least one verified quote |
| Related tests | TC-FR-15-P, TC-FR-15-N, TC-AI-03 |
| Dependencies | FR-03 |

### FR-16 Human Review

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-16; R2 00:42 |
| Classification | Confirmed stakeholder requirement |
| Actor | Reviewer |
| Preconditions | AI output exists |
| Expected behaviour | Review, correct, approve or reject any extraction or compliance result beside the highlighted source. |
| Inputs | Review action |
| Outputs | Reviewed record and history |
| Exceptional scenarios | Concurrent edit returns 409 and shows both values |
| Acceptance criteria | Correction persists, keeps the original value and appears in audit history |
| Related tests | TC-FR-16-P, TC-FR-16-N |
| Dependencies | FR-15, FR-42 |

### FR-17 Database Storage

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-17 |
| Classification | SRS-derived |
| Actor | System |
| Preconditions | Database available |
| Expected behaviour | Persist tenders, requirements, results, evidence and related data in the shared system of record. |
| Inputs | Domain data |
| Outputs | Durable records |
| Exceptional scenarios | Failed transaction leaves no partial state |
| Acceptance criteria | A forced failure mid-import leaves prior data unchanged |
| Related tests | TC-FR-17-P, TC-FR-17-N, TC-REC-04 |
| Dependencies | None |

### FR-18 Tender Tracking

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-18; R2 17:30 |
| Classification | Confirmed stakeholder requirement |
| Actor | Bid Desk |
| Preconditions | Tenders exist |
| Expected behaviour | Show status, deadlines, progress, outstanding items and outcome across tenders. |
| Inputs | Tender data |
| Outputs | Tracker view |
| Exceptional scenarios | Passed deadline is highlighted |
| Acceptance criteria | A user sees what is done and pending for 10 concurrent tenders |
| Related tests | TC-FR-18-P, TC-FR-18-N |
| Dependencies | FR-20, FR-31 |

### FR-19 Multi-User Access

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-19; R2 17:55; R2 1:00:44 |
| Classification | SRS-derived |
| Actor | Administrator |
| Preconditions | Admin user exists |
| Expected behaviour | Authenticate users and enforce role-based access across API and UI. |
| Inputs | Credentials, role grants |
| Outputs | Sessions and permissions |
| Exceptional scenarios | Unauthorised action returns 403 and is audited |
| Acceptance criteria | Each role in the matrix passes allow and deny API tests |
| Related tests | TC-FR-19-P, TC-FR-19-N, TC-SEC-04 |
| Dependencies | None |

### FR-20 Task Assignment

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS FR-20; HN item 6; R2 15:09 |
| Classification | Clarification from meeting |
| Actor | Bid Desk |
| Preconditions | Tender exists |
| Expected behaviour | Assign requirements or documents to a person with a due date in bulk; no automatic routing in R1. |
| Inputs | Items, assignee, due date |
| Outputs | Tasks |
| Exceptional scenarios | Inactive assignee is rejected |
| Acceptance criteria | Assigning 5 items takes one action; the assignee sees them; the state machine in Doc 07 holds |
| Related tests | TC-FR-20-P, TC-FR-20-N |
| Dependencies | FR-19 |

### FR-21 Historical Data

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R1 |
| Origin | SRS FR-21; R2 1:33:00 |
| Classification | SRS-derived |
| Actor | System |
| Preconditions | Tender closed |
| Expected behaviour | Retain tender records, outcome and verified results for reporting and learning. |
| Inputs | Closed tender |
| Outputs | Retained record |
| Exceptional scenarios | Retention delete requires administrator approval |
| Acceptance criteria | A closed tender stays searchable and read-only |
| Related tests | TC-FR-21-P, TC-FR-21-N |
| Dependencies | FR-17 |

### FR-22 Document Version Control

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 26:05; RFP p.49 |
| Classification | Confirmed stakeholder requirement |
| Actor | Bid Desk |
| Preconditions | Tender exists |
| Expected behaviour | Keep immutable versions, link supersession and record the effective date; addenda can be added at any time. |
| Inputs | New document |
| Outputs | Version chain |
| Exceptional scenarios | Superseded items are flagged, not overwritten |
| Acceptance criteria | After adding an addendum, the older version remains viewable and affected items are listed |
| Related tests | TC-FR-22-P, TC-FR-22-N, TC-WF-02 |
| Dependencies | FR-01 |

### FR-23 OCR and No-Text Page Routing

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS 17.2; GEM-SIDBI has zero characters |
| Classification | Sample-derived observation |
| Actor | Worker |
| Preconditions | Document parsing |
| Expected behaviour | Detect page-level text quality and route poor pages to OCR; mark text_source per page. |
| Inputs | Pages |
| Outputs | Text with source and confidence |
| Exceptional scenarios | Low OCR confidence marks numbers for review |
| Acceptance criteria | GEM-SIDBI key fields match ground truth after OCR |
| Related tests | TC-FR-23-P, TC-FR-23-N |
| Dependencies | FR-02 |

### FR-24 Conflict Detection

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | RFP p.77 vs GEM-BOB p.1; R2 1:13:13 |
| Classification | Sample-derived observation |
| Actor | Worker |
| Preconditions | Requirements from 2+ places |
| Expected behaviour | Detect differing values for the same attribute and raise a conflict record with all sources. |
| Inputs | Requirements |
| Outputs | Conflict records |
| Exceptional scenarios | Never auto-select a winner |
| Acceptance criteria | The MSE turnover and bid-validity conflicts are detected |
| Related tests | TC-FR-24-P, TC-FR-24-N, TC-AI-04 |
| Dependencies | FR-22 |

### FR-25 Conflict Resolution

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | Phase 1 finding; PB 291 unanswered |
| Classification | Proposed improvement |
| Actor | Bid Desk |
| Preconditions | Conflict exists |
| Expected behaviour | A person records the chosen value, basis and any pre-bid action. |
| Inputs | Decision |
| Outputs | Resolved conflict |
| Exceptional scenarios | Unresolved critical conflict blocks go/no-go approval |
| Acceptance criteria | Resolution is audited and go/no-go shows unresolved count |
| Related tests | TC-FR-25-P, TC-FR-25-N |
| Dependencies | FR-24, FR-42 |

### FR-26 Company Evidence Repository

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 9:17; R2 11:47 |
| Classification | Confirmed stakeholder requirement |
| Actor | Bid Desk |
| Preconditions | Organisation exists |
| Expected behaviour | Store certificates, financials, POs and reusable facts with validity dates; allow per-tender uploads. |
| Inputs | Files, fields |
| Outputs | Company evidence records |
| Exceptional scenarios | Expired evidence is flagged |
| Acceptance criteria | Incorporation certificate and 3 POs are stored, searchable and reusable |
| Related tests | TC-FR-26-P, TC-FR-26-N |
| Dependencies | FR-13 |

### FR-27 Eligibility Self-Assessment

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 9:17 'data not found' |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | FR-05 and FR-26 data |
| Expected behaviour | Compare criteria with company evidence by deterministic rules where numeric; mark met, not_met, data_not_found or needs_review. |
| Inputs | Requirements, company data |
| Outputs | Eligibility assessment |
| Exceptional scenarios | Missing data yields data_not_found |
| Acceptance criteria | Turnover and age checks are exact; absent PO yields data_not_found |
| Related tests | TC-FR-27-P, TC-FR-27-N |
| Dependencies | FR-05, FR-26 |

### FR-28 Go/No-Go Brief

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 16:33; R2 48:50 |
| Classification | Confirmed stakeholder requirement |
| Actor | Manager |
| Preconditions | Assessment exists |
| Expected behaviour | Show blockers, conflicts, gaps, score estimate and reasons; a human records go or no-go. |
| Inputs | Assessment data |
| Outputs | Brief and recorded decision |
| Exceptional scenarios | System never records the decision itself |
| Acceptance criteria | Brief lists every failed mandatory item with source; decision needs an authorised user |
| Related tests | TC-FR-28-P, TC-FR-28-N, TC-WF-01 |
| Dependencies | FR-25, FR-27 |

### FR-29 Scoring and QCBS Calculation

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R1 |
| Origin | R2 48:50; R2 1:19:45; RFP p.35 |
| Classification | Confirmed stakeholder requirement |
| Actor | Bid Desk |
| Preconditions | Scoring rules extracted and verified |
| Expected behaviour | Compute estimated technical marks, L1 or QCBS score and required price scenario from verified rules. |
| Inputs | Verified rules, assumed marks, prices |
| Outputs | Score scenarios |
| Exceptional scenarios | Unverified rule blocks calculation |
| Acceptance criteria | Reproduces the RFP p.35 example: 83.3, 92.2 and 97.3 |
| Related tests | TC-FR-29-P, TC-FR-29-N, TC-AI-05 |
| Dependencies | FR-28 |

### FR-30 Compliance Sheet Export

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 1:17:29; RFP p.46 |
| Classification | Confirmed stakeholder requirement |
| Actor | Pre-Sales |
| Preconditions | Approved results |
| Expected behaviour | Export the sheet in tender order with response code, remark, file and page; warn on banned phrases such as 'as given in brochure'. |
| Inputs | Approved results |
| Outputs | XLSX and DOCX |
| Exceptional scenarios | Unreviewed rows are excluded or watermarked |
| Acceptance criteria | Table A exports 90 rows in order; banned phrase raises a warning |
| Related tests | TC-FR-30-P, TC-FR-30-N, TC-WF-03 |
| Dependencies | FR-14, FR-16 |

### FR-31 Required Document Checklist

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 1:21:59; RFP pp.72-73 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Generate a list of required submissions with exact required names, owner and status. |
| Inputs | Requirements |
| Outputs | Checklist |
| Exceptional scenarios | Ambiguous item needs review |
| Acceptance criteria | The 18 Annexure 01 items appear with status |
| Related tests | TC-FR-31-P, TC-FR-31-N |
| Dependencies | FR-05, FR-11 |

### FR-32 Annexure Progress Tracker

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 1:01:51 |
| Classification | Confirmed stakeholder requirement |
| Actor | Bid Desk |
| Preconditions | Checklist exists |
| Expected behaviour | Show annexures done, pending and owner, such as 10 of 40 done. |
| Inputs | Checklist |
| Outputs | Progress view |
| Exceptional scenarios | Duplicate required name is flagged |
| Acceptance criteria | Status updates in one click and totals are correct |
| Related tests | TC-FR-32-P, TC-FR-32-N |
| Dependencies | FR-20, FR-31 |

### FR-33 Annexure Split and Naming

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R2 |
| Origin | R2 23:52 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | CDR available |
| Expected behaviour | Split annexures into editable named files with exact required names. |
| Inputs | CDR |
| Outputs | DOCX files and index |
| Exceptional scenarios | Layout loss is flagged per file |
| Acceptance criteria | 22 BoB annexures output with correct names and no duplicates |
| Related tests | TC-FR-33-P, TC-FR-33-N |
| Dependencies | FR-03 |

### FR-34 Annexure Auto-Fill

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R2 |
| Origin | R2 23:18 |
| Classification | Confirmed stakeholder requirement |
| Actor | Bid Desk |
| Preconditions | FR-33 and company data |
| Expected behaviour | Fill known fields from verified company data; leave unknown fields visibly blank for human completion. |
| Inputs | Template, company data |
| Outputs | Filled draft |
| Exceptional scenarios | Unknown field is never invented |
| Acceptance criteria | Annexure 07 fields fill from verified data and blanks stay marked |
| Related tests | TC-FR-34-P, TC-FR-34-N |
| Dependencies | FR-26, FR-33 |

### FR-35 Pre-Bid Query Drafts

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R2 |
| Origin | R2 26:47; R2 50:30; RFP p.97 |
| Classification | Confirmed stakeholder requirement |
| Actor | Bid Desk |
| Preconditions | Conflicts or blockers exist |
| Expected behaviour | Draft queries in the tender's format from conflicts, blockers and ambiguity; human edits and sends outside the system. |
| Inputs | Conflicts, blockers |
| Outputs | Query sheet |
| Exceptional scenarios | Missed pre-bid date warns the user |
| Acceptance criteria | Exports Annexure 09 format with page and clause references |
| Related tests | TC-FR-35-P, TC-FR-35-N |
| Dependencies | FR-24, FR-28 |

### FR-36 Reminders and Escalation Alerts

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R2 |
| Origin | R2 20:11 |
| Classification | Clarification from meeting |
| Actor | System |
| Preconditions | Open tasks |
| Expected behaviour | Show in-app alerts for overdue tasks and near deadlines; optional email by configured local SMTP. |
| Inputs | Tasks, deadlines |
| Outputs | Alerts |
| Exceptional scenarios | Mail failure is logged and retried |
| Acceptance criteria | A task held 3 days alerts the single point of contact |
| Related tests | TC-FR-36-P, TC-FR-36-N |
| Dependencies | FR-20 |

### FR-37 OEM Confirmation Record

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R1 |
| Origin | R2 35:06; R2 1:02:42 |
| Classification | Confirmed stakeholder requirement |
| Actor | Pre-Sales |
| Preconditions | Compliance item exists |
| Expected behaviour | Attach OEM confirmation email and MAF as evidence linked to items. |
| Inputs | EML, MSG or PDF |
| Outputs | OEM evidence link |
| Exceptional scenarios | Unsigned item stays pending |
| Acceptance criteria | A saved email is linked to selected items and retained immutably |
| Related tests | TC-FR-37-P, TC-FR-37-N |
| Dependencies | FR-16 |

### FR-38 Deadline and Extension Management

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 26:47; RFP p.41 |
| Classification | Confirmed stakeholder requirement |
| Actor | Bid Desk |
| Preconditions | Tender exists |
| Expected behaviour | Track pre-bid, submission and opening dates with history; a new extension updates all alerts. |
| Inputs | Date change |
| Outputs | Date history |
| Exceptional scenarios | Date change requires a reason or source document |
| Acceptance criteria | Extending the date updates tracker and keeps history |
| Related tests | TC-FR-38-P, TC-FR-38-N |
| Dependencies | FR-22 |

### FR-39 Pausable Resumable Processing

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 57:16 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | Job running |
| Expected behaviour | Checkpoint per stage and chunk; resume after stop, crash or worker absence. |
| Inputs | Job checkpoint |
| Outputs | Continued job |
| Exceptional scenarios | Corrupt checkpoint restarts that stage only |
| Acceptance criteria | Killing the worker mid-run loses at most one chunk of work |
| Related tests | TC-FR-39-P, TC-FR-39-N, TC-REC-01 |
| Dependencies | FR-50 |

### FR-40 Structured Export

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R1 |
| Origin | R2 1:01:16 |
| Classification | Confirmed stakeholder requirement |
| Actor | Any user |
| Preconditions | Results exist |
| Expected behaviour | Export a tender's results as JSON that validates against the published schemas. |
| Inputs | Tender |
| Outputs | JSON bundle |
| Exceptional scenarios | Permission denied is audited |
| Acceptance criteria | Export validates against the schemas |
| Related tests | TC-FR-40-P, TC-FR-40-N |
| Dependencies | FR-17 |

### FR-41 Figure Handling

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R1 |
| Origin | R2 37:07 |
| Classification | Clarification from meeting |
| Actor | Pre-Sales |
| Preconditions | Figure detected |
| Expected behaviour | Flag figures, let a person enter a signed-off description used as text; do not let AI assume content. |
| Inputs | Figure, description |
| Outputs | Verified description |
| Exceptional scenarios | Undescribed figure stays a coverage warning |
| Acceptance criteria | A described diagram is usable as evidence with reviewer identity |
| Related tests | TC-FR-41-P, TC-FR-41-N |
| Dependencies | FR-16 |

### FR-42 Audit History

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | SRS NFR-08; R2 1:05:03 |
| Classification | SRS-derived |
| Actor | System |
| Preconditions | Any change |
| Expected behaviour | Append an immutable event for every important action, including model and prompt versions. |
| Inputs | Domain event |
| Outputs | Audit record |
| Exceptional scenarios | Failed audit write rolls back the action |
| Acceptance criteria | Every state change appears; update and delete on audit rows are denied |
| Related tests | TC-FR-42-P, TC-FR-42-N, TC-SEC-06 |
| Dependencies | FR-17 |

### FR-43 Verified Feedback Capture

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | R2 1:32:01 |
| Classification | Confirmed stakeholder requirement |
| Actor | Reviewer |
| Preconditions | Review action |
| Expected behaviour | Store each correction with before, after, reason code, reviewer, source and run version. |
| Inputs | Review action |
| Outputs | Feedback record |
| Exceptional scenarios | Unverified AI output is never stored as verified |
| Acceptance criteria | A correction yields a schema-valid feedback record |
| Related tests | TC-FR-43-P, TC-FR-43-N, TC-AI-07 |
| Dependencies | FR-16 |

### FR-44 Evaluation Dataset Promotion

| Attribute | Value |
|---|---|
| Priority | Should |
| Release | R2 |
| Origin | R2 1:32:09 |
| Classification | Proposed improvement |
| Actor | AI Steward |
| Preconditions | Verified feedback |
| Expected behaviour | Promote approved feedback into a versioned evaluation set after a second check. |
| Inputs | Feedback |
| Outputs | Dataset version |
| Exceptional scenarios | Client-confidential sample stays in its organisation |
| Acceptance criteria | A promoted case runs in the next regression |
| Related tests | TC-FR-44-P, TC-FR-44-N |
| Dependencies | FR-43 |

### FR-45 Intelligence Pack Versioning

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | Master prompt section 7 |
| Classification | Proposed improvement |
| Actor | AI Steward |
| Preconditions | Regression passed |
| Expected behaviour | Version prompts, rules, taxonomies and model settings as a pack; activate and roll back; record the pack on every run. |
| Inputs | Pack |
| Outputs | Active pack |
| Exceptional scenarios | Failed gate blocks activation |
| Acceptance criteria | Rollback restores the previous behaviour on a fixed fixture |
| Related tests | TC-FR-45-P, TC-FR-45-N, TC-AI-06 |
| Dependencies | FR-42 |

### FR-46 Historical Clause Memory

| Attribute | Value |
|---|---|
| Priority | Could |
| Release | R3 |
| Origin | R2 1:32:16 |
| Classification | Confirmed stakeholder requirement |
| Actor | Worker |
| Preconditions | Verified records |
| Expected behaviour | Retrieve verified clauses from earlier tenders of the same organisation as extraction hints, never as evidence. |
| Inputs | Verified clauses |
| Outputs | Hints |
| Exceptional scenarios | Other organisations' data is excluded |
| Acceptance criteria | A repeated clause improves recall without cross-organisation retrieval |
| Related tests | TC-FR-46-P, TC-FR-46-N |
| Dependencies | FR-43, FR-44 |

### FR-47 Section Pattern Analysis

| Attribute | Value |
|---|---|
| Priority | Could |
| Release | R3 |
| Origin | R2 1:32:41 |
| Classification | Confirmed stakeholder requirement |
| Actor | AI Steward |
| Preconditions | Corpus of tenders |
| Expected behaviour | Report section frequency per buyer to refine taxonomy. |
| Inputs | CDR corpus |
| Outputs | Pattern report |
| Exceptional scenarios | Small sample is labelled low confidence |
| Acceptance criteria | Report over 30 tenders is reproducible |
| Related tests | TC-FR-47-P, TC-FR-47-N |
| Dependencies | FR-02 |

### FR-48 Management Reports

| Attribute | Value |
|---|---|
| Priority | Could |
| Release | R2 |
| Origin | SRS 19.2 |
| Classification | SRS-derived |
| Actor | Manager |
| Preconditions | Data exists |
| Expected behaviour | Show win rate, workload, overdue and processing quality. |
| Inputs | Tender data |
| Outputs | Dashboards |
| Exceptional scenarios | Empty data handled |
| Acceptance criteria | Totals match database queries |
| Related tests | TC-FR-48-P, TC-FR-48-N |
| Dependencies | FR-18 |

### FR-49 OEM External Access

| Attribute | Value |
|---|---|
| Priority | Could |
| Release | R3 |
| Origin | R2 1:02:28 (raised, undecided) |
| Classification | Proposed improvement |
| Actor | OEM |
| Preconditions | Stakeholder approval |
| Expected behaviour | Give an OEM scoped access to one sheet; email remains the evidence of record. |
| Inputs | Invitation |
| Outputs | Scoped response |
| Exceptional scenarios | Access limited to named item |
| Acceptance criteria | Deferred until approved |
| Related tests | TC-FR-49-P, TC-FR-49-N |
| Dependencies | FR-19 |

### FR-50 Job Orchestration and Monitoring

| Attribute | Value |
|---|---|
| Priority | Must |
| Release | R1 |
| Origin | Hub-and-worker architecture (ADR-002) |
| Classification | Proposed improvement |
| Actor | Administrator |
| Preconditions | Worker registered |
| Expected behaviour | Queue jobs, lease them to workers, retry, expire leases and show progress. |
| Inputs | Job |
| Outputs | Status and result |
| Exceptional scenarios | Expired lease returns the job to the queue |
| Acceptance criteria | A job survives worker loss and finishes on another worker |
| Related tests | TC-FR-50-P, TC-FR-50-N, TC-REC-02 |
| Dependencies | FR-17 |

## 6. Non-functional requirements

Targets are proposals until Gate 1.

| ID | Attribute | Measurable requirement | Verification | Test | Owner |
|---|---|---|---|---|---|
| NFR-01 | Accuracy | Critical numeric and date fields: 100% exact after review; at least 98% before review. F1 at least 0.90 by category. | Evaluation harness against ground truth | TC-NFR-01 | Nahyan |
| NFR-02 | Completeness | Recall of mandatory and disqualifying requirements at least 0.95 before review; page coverage report shows 100% of pages accounted for. | Evaluation harness; coverage report | TC-NFR-02 | Nahyan |
| NFR-03 | Performance | Benchmarks at 20, 50, 200 pages and the 214-page RFP on the reference laptop; triage brief within 30 minutes; full run within 4 hours (provisional). UI p95 under 500 ms. | Benchmark script; Locust | TC-NFR-03 | Darshan |
| NFR-04 | Cost Efficiency | Core function has zero mandatory paid API; cost per tender recorded and under Rs 100 in energy-only local mode (provisional). | Run manifest | TC-NFR-04 | Nahyan |
| NFR-05 | Scalability | 20 concurrent users and 50 active tenders on the reference hub (provisional). | Load test | TC-NFR-05 | Mithun |
| NFR-06 | Reliability | No acknowledged result lost across kill tests; job retry bounded at 3. | Recovery test | TC-NFR-06 | Mithun |
| NFR-07 | Security | OWASP ASVS Level 1 checklist passed; no high findings open at release. | Security checklist; dependency scan | TC-NFR-07, TC-SEC-01, TC-SEC-02, TC-SEC-03 | Mithun |
| NFR-08 | Auditability | 100% of state changes have audit events with actor, time, before and after. | Audit test | TC-NFR-08 | Mithun |
| NFR-09 | Usability | Reviewer verifies a 90-row table in at most 20% of baseline manual time (stakeholder target); SUS at least 70. | Timed UAT | TC-NFR-09 | Jason |
| NFR-10 | Evidence Integrity | 100% of displayed AI claims have a verified source quote; evidence precision at least 0.90. | Evaluation harness | TC-NFR-10 | Nahyan |
| NFR-11 | Safe Abstention | False-compliant rate at most 1% on mandatory items; unsupported-answer rate at most 1%. | Evaluation harness | TC-NFR-11 | Nahyan |
| NFR-12 | Recoverability | Restore from backup verified; RPO 24 hours, RTO 4 hours for the hub (provisional). | Restore drill | TC-NFR-12, TC-REC-03 | Mithun |
| NFR-13 | Replaceability | Parser, LLM, embedding model or OCR swap needs no change outside its adapter and pack. | Adapter contract test | TC-NFR-13 | Darshan |
| NFR-14 | Data Isolation | Zero cross-organisation records in automated isolation tests. | Isolation test | TC-NFR-14, TC-SEC-05 | Mithun |
| NFR-15 | Licensing | All shipped components have a recorded licence; no AGPL or non-commercial dependency in the runtime path. | Licence scan | TC-NFR-15 | Mithun |
| NFR-16 | Local Operation | Complete core flow works with internet disconnected after install. | Offline test | TC-NFR-16, TC-SEC-07 | Darshan |
| NFR-17 | Reproducibility | Each run records parser, model, pack and config; re-run on the same inputs gives the same schema-valid fields at seed-fixed settings. | Run comparison | TC-NFR-17 | Nahyan |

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
| R1 | FR-01, FR-02, FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, FR-16, FR-17, FR-18, FR-19, FR-20, FR-21, FR-22, FR-23, FR-24, FR-25, FR-26, FR-27, FR-28, FR-29, FR-30, FR-31, FR-32, FR-37, FR-38, FR-39, FR-40, FR-41, FR-42, FR-43, FR-45, FR-50 |
| R2 | FR-33, FR-34, FR-35, FR-36, FR-44, FR-48 |
| R3 | FR-46, FR-47, FR-49 |

## 14. Provisional requirements needing approval

| Item | Why |
|---|---|
| FR-08 acceptance | No goods tender supplied |
| FR-13 to FR-15 acceptance | No product documents supplied |
| FR-25, FR-45 | New proposals not raised with the stakeholder |
| All numeric NFR targets | Proposed by the team |
| R1 scope size | 41 requirements may exceed capacity |
| Mandatory login | Meeting was ambiguous |
