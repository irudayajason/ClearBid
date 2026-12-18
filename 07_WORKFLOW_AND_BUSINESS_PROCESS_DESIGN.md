# 07 Workflow and Business Process Design

| Field | Value |
|---|---|
| Document ID | TIP-DOC-07 |
| Version | 0.1 |
| Status | Proposed, awaiting Gate 2. Approval steps are unconfirmed (O-07) |
| Date | 2 November 2026 |
| Owner | Mithun (engine), Jason (experience) |
| Purpose | Define roles, lifecycle and state machines |
| Scope | R1 manual workflow; later automation marked |
| Related documents | 02, 03, 06 |
| Assumptions | Role names follow the meeting; the approval hierarchy needs confirmation |
| References | R2 13:39 to 17:30, 35:38; HN item 6 |

**Revision history:** 0.1, 2 Nov 2026, first draft.

## 1. Stakeholder view

One person, usually the bid desk, runs each tender. The system breaks down the work and shows what is pending. People assign tasks, and people approve. "It should not add to the work" (R2 1:02:04), so assigning must be quicker than doing it.

## 2. Roles and permissions

| Permission | Bid Desk | Sales | Pre-Sales | Finance | Commercial | Manager | Admin | AI Steward | Viewer |
|---|---|---|---|---|---|---|---|---|---|
| View tender | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Create tender, upload | Yes | Yes | Yes | No | No | Yes | No | No | No |
| Review requirements | Yes | No | Yes | Own items | Own items | Yes | No | No | No |
| Resolve conflicts | Yes | No | Yes | No | No | Yes | No | No | No |
| Review compliance | No | No | Yes | No | No | Yes | No | No | No |
| Assign tasks | Yes | Yes | No | No | No | Yes | No | No | No |
| Record go/no-go | No | No | No | No | No | Yes | No | No | No |
| Final bid approval | No | No | No | No | No | Yes | No | No | No |
| View prices | Yes | Yes | No | Yes | Yes | Yes | No | No | No |
| Manage users | No | No | No | No | No | No | Yes | No | No |
| Activate pack | No | No | No | No | No | No | No | Yes | No |

The matrix is a proposal. Administrators manage access, not tender content (separation of duties).

## 3. End-to-end swimlane

```mermaid
flowchart TB
  subgraph BD[Bid Desk]
    A1[Create tender, upload package] --> A2[Check extracted items]
    A3[Resolve conflicts] --> A4[Assign tasks]
    A5[Assemble and final check] --> A6[Sign, upload to portal outside system]
  end
  subgraph SYS[System]
    S1[Parse and extract] --> S2[Conflicts, checklist, assessment]
    S3[Compliance proposals]
  end
  subgraph MG[Manager]
    M1[Go/no-go] 
    M2[Final approval]
  end
  subgraph PS[Pre-Sales]
    P1[Upload product documents] --> P2[Review compliance, get OEM confirmation]
  end
  subgraph FN[Finance and Commercial]
    F1[Provide documents, EMD, PBG inputs]
    F2[Pricing]
  end
  A1 --> S1
  S2 --> A2 --> A3 --> M1
  M1 -- go --> A4
  A4 --> P1 & F1
  P1 --> S3 --> P2
  P2 & F1 & F2 --> A5 --> M2 --> A6
```

## 4. Tender lifecycle

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> processing: Analysis started
  processing --> analysis_ready: Jobs finished
  processing --> draft: Analysis cancelled
  analysis_ready --> go_no_go_pending: Bid Desk requests decision
  go_no_go_pending --> no_go: Manager decides no-go
  go_no_go_pending --> in_preparation: Manager decides go
  in_preparation --> final_review: Bid Desk completes items
  final_review --> in_preparation: Manager returns
  final_review --> ready_to_submit: Manager approves
  ready_to_submit --> submitted: Bid Desk records submission
  submitted --> won: Outcome recorded
  submitted --> lost: Outcome recorded
  no_go --> go_no_go_pending: Manager reopens
  in_preparation --> withdrawn: Manager
  ready_to_submit --> withdrawn: Manager
  draft --> cancelled
  analysis_ready --> cancelled
```

| Transition | Who | Guard |
|---|---|---|
| analysis_ready to go_no_go_pending | Bid Desk | Coverage report shown |
| go_no_go_pending to in_preparation | Manager | No open critical conflict; rationale recorded |
| in_preparation to final_review | Bid Desk | All mandatory checklist items done, or waiver recorded |
| final_review to ready_to_submit | Manager | No pending critical review |
| ready_to_submit to submitted | Bid Desk | Portal reference recorded |

A new addendum while in preparation does **not** change the state automatically. It flags affected items and creates a review banner. If submission date changes, the date history records it (FR-38).

## 5. Pre-bid sub-process

Key dates: Release, then Pre-bid query, then Submission (HN). A warning appears when the pre-bid date is near and blockers exist. In R1, queries are written by the user. In R2, the system drafts them in the tender's format (FR-35). Queries are sent by a person, following tender rules such as RFP p.42 (written only) and p.97 (Excel by email).

## 6. Task lifecycle

```mermaid
stateDiagram-v2
  [*] --> open
  open --> in_progress: Assignee starts
  in_progress --> submitted: Assignee submits
  open --> submitted: Direct submit
  submitted --> approved: Reviewer approves
  submitted --> rejected: Reviewer rejects with reason
  rejected --> in_progress: Assignee rework
  approved --> reopened: Reviewer reopens with reason
  reopened --> in_progress
  open --> cancelled
  in_progress --> cancelled
```

- **Reassign:** bid desk or manager; new assignee sees it at once; history is kept.
- **Escalate (R1):** manual, using the overdue view. **R2:** automatic alert after a set idle period (FR-36).
- **External input:** an OEM or colleague replies by mail; the owner uploads the reply against the task (R2 1:02:22).

## 7. Compliance item lifecycle

```mermaid
stateDiagram-v2
  [*] --> proposed
  proposed --> in_review: Reviewer opens
  in_review --> approved
  in_review --> corrected
  in_review --> rejected
  corrected --> oem_pending: OEM sign-off requested
  approved --> oem_pending: OEM sign-off requested
  oem_pending --> oem_confirmed: Email attached
  oem_pending --> corrected: OEM disagrees
  approved --> stale: Source changed
  corrected --> stale: Source changed
  oem_confirmed --> stale: Source changed
  stale --> in_review
```

`stale` protects against addenda quietly invalidating earlier approval.

## 8. Decisions: human vs system

| Action | Who | Rule |
|---|---|---|
| Parse, extract, propose status | System | Always labelled proposed |
| Detect conflict | System | Never resolves it |
| Mark data_not_found | System | From rules |
| Resolve conflict | Human | Mandatory |
| Go/no-go | Human | Mandatory, Manager |
| Compliance approval for mandatory items | Human | Mandatory |
| RC/RD commitment | Human | Mandatory |
| OEM confirmation | Human records | Evidence required |
| Final approval | Human | Mandatory, Manager |
| Submit bid, sign, send mail | Human, outside the system | Always |
| Low-risk metadata approval | Human | Optional bulk approve for non-critical items |

## 9. Version differences

| Feature | R1 | R2 and later |
|---|---|---|
| Assignment | Manual bulk | Suggested by item type |
| Reminders | Overdue view | In-app alerts, optional SMTP |
| EMD request | Task | Generated request routed to finance |
| OEM | Email, attached | Optional scoped access (R3) |
| Routing | None | Rules, after approval |

## 10. Notifications

R1 shows in-app badges only, no outbound messages. R2 adds alert events and optional company SMTP. External message sending stays off by default.

## 11. Audit

Every transition stores actor, time, from, to, reason and the related version. See FR-42 and Document 09.
