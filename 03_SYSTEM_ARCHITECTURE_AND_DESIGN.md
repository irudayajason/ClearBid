# 03 System Architecture and Detailed Design

| Field | Value |
|---|---|
| Document ID | TIP-DOC-03 |
| Version | 0.1 |
| Status | Proposed, awaiting Gate 2 |
| Date | 2 November 2026 |
| Owner | Mithun (platform), Darshan (pipeline), reviewed by all |
| Purpose | Define the architecture and detailed design |
| Scope | All R1 components, with evolution paths |
| Related documents | 02, 04, 05, 06, 07, 09 |
| Assumptions | Hub machine availability is unconfirmed (A-03) |
| References | ADR-001 to ADR-014 |

**Revision history:** 0.1, 2 Nov 2026, first draft.

## 1. Stakeholder view

All company data lives in one place, the hub. People use a browser. Heavy AI work can run on a separate laptop that connects to the hub and picks up jobs when available. If that laptop is off, jobs wait. Nothing is lost, and no one's copy of the data diverges.

## 2. Architecture style

**Decision:** modular monolith plus pull-based workers (ADR-001, ADR-002).

| Option | Verdict | Reason |
|---|---|---|
| Microservices | Rejected | Four people; no independent scaling need; costly operations |
| Modular monolith + workers | **Selected** | Single deployable, strict modules, isolated heavy processing |
| Desktop app per laptop with sync | Rejected | Data divergence, conflict resolution, weak audit |
| Peer-to-peer sync | Rejected | Complex and unnecessary |
| Paid cloud SaaS | Rejected as a requirement | Conflicts with the "locally" direction; optional later |

## 3. System context

```mermaid
flowchart TB
  subgraph Org[Partner organisation]
    BD[Bid Desk] & PS[Pre-Sales] & FI[Finance] & MG[Manager] & AD[Admin] --> TIP[Tender Intelligence Platform]
  end
  OEM[OEM] -. email, outside system .-> BD
  GeM[GeM and buyer portals] -. manual download and upload .-> BD
  SMTP[Company SMTP, optional R2] -.-> TIP
```

## 4. Logical components

```mermaid
flowchart LR
  subgraph T1[Team 1: Platform]
    WEB[apps/web]
    subgraph API[apps/api modular monolith]
      ID[identity]; TN[tenders]; DOC[documents]; JOB[jobs]; RV[review]; WF[workflow]; CO[company]; PR[products]; EX[exports]; AU[audit]; PK[packs registry]
    end
  end
  subgraph T2[Team 2: Intelligence]
    WK[intelligence/worker]
    DI[docintel: parse, ocr, tables, structured]
    AI[aiengine: extract, reconcile, rules, retrieval, compliance, evidence, packs]
    EV[eval harness]
  end
  WEB --> API
  WK -->|contract: worker API| JOB
  WK --> DI --> AI
  EV --> DI & AI
```

**Module rule:** a module exposes a service interface; other modules cannot touch its tables. An import-linter test in CI enforces it. `docintel` and `aiengine` must import nothing from `apps/`, and they run from the command line with no hub.

## 5. Deployment architecture

```mermaid
flowchart TB
  subgraph LAN[Office LAN or VPN]
    L1[User laptops: browser only]
    subgraph HUB[Hub host: Docker Compose]
      CADDY[Caddy TLS] --> WEBS[Static web] & APIS[API]
      APIS --> PG[(PostgreSQL 18 + pgvector)]
      APIS --> FS[(File store volume)]
      BK[Backup job] --> PG & FS
    end
    W1[Worker on GPU laptop]
    W2[Optional worker on hub, CPU]
  end
  L1 -->|HTTPS| CADDY
  W1 -->|HTTPS outbound, bearer token| CADDY
```

| Profile | Machines | Use |
|---|---|---|
| Solo | One laptop runs all | Matches stakeholder's one-laptop view; development; demos |
| Team (recommended) | Always-on hub + GPU worker laptop | Normal use |
| Server | On-premises server with GPU | Larger organisation |

**Where components run:**

| Component | User laptop | Shared hub | GPU laptop | Future |
|---|---|---|---|---|
| Browser UI | Yes | No | No | |
| API, DB, files | Solo only | Yes | No | Server |
| Parsing, OCR | Solo only | Optional CPU | Preferred | Server |
| LLM, embeddings | Solo only | Only with capable hardware | Preferred | Server |

**Why not a database on each laptop:** authoritative tender state, tasks and approvals must have a single writer. Workers only hold temporary copies, deleted on completion, and never hold a second source of truth.

**Hub reality check:** if no always-on machine exists, one laptop acts as hub during working hours. This limits availability, but data stays safe. See A-03.

## 6. Runtime flow

```mermaid
sequenceDiagram
  actor U as Bid Desk
  participant A as API
  participant D as DB
  participant W as Worker
  U->>A: Upload package
  A->>D: Store versions, queue parse jobs (one transaction)
  W->>A: Lease job
  A-->>W: Job + lease
  W->>A: Download document
  loop every stage
    W->>A: Heartbeat, checkpoint
  end
  W->>A: Submit result (idempotent)
  A->>A: Validate against schema
  A->>D: Commit result, audit, next job
  U->>A: View requirements
  U->>A: Approve or correct
  A->>D: Update, feedback, audit (one transaction)
```

## 7. Processing pipeline

```mermaid
flowchart LR
  A[Validate file] --> B[Page triage]
  B --> C{Text OK?}
  C -- yes --> D[Layout and table parse]
  C -- no --> E[OCR]
  E --> D
  D --> F[CDR]
  F --> G[Structured extractors: rules, templates, tables]
  F --> H[Exhaustive LLM extraction]
  G & H --> I[Validate and verify quotes]
  I --> J[Reconcile across documents]
  J --> K[Eligibility rules]
  J --> L[Compliance mapping with retrieval]
  K & L --> M[Human review]
```

## 8. Data flow and integration boundaries

```mermaid
flowchart TB
  P[PDF, DOCX, XLSX] --> S[Immutable file store]
  S --> C[CDR JSON]
  C --> R[Requirements]
  R --> X[Conflicts]
  R --> M[Compliance results]
  V[Company and product evidence] --> M
  R & M --> H[Human review]
  H --> FB[Feedback]
  FB --> E[Eval dataset]
  E --> PK[Next intelligence pack]
  PK --> R
```

The only runtime link between teams is the worker API plus JSON schemas in `contracts/` (ADR-005). Team 2 ships a CLI, so testing needs no platform.

## 9. Module design

| Module | Responsibility | Inputs | Outputs | Owner |
|---|---|---|---|---|
| identity | Login, sessions, roles, org scoping | Credentials | Principal | Mithun |
| tenders | Case, dates, lifecycle | Commands | Tender | Mithun, Jason (UI) |
| documents | Versions, hashing, storage | Files | Metadata | Mithun |
| jobs | Queue, leases, retries | Commands, worker calls | Status | Mithun |
| review | Reviews, conflicts, feedback | Actions | Updated records | Mithun, Jason (UI) |
| workflow | State machines, tasks, decisions | Commands | Transitions | Mithun |
| company, products | Evidence libraries | Files, fields | Records | Mithun, Jason (UI) |
| exports | XLSX, DOCX, JSON | Approved data | Files | Mithun |
| audit | Append-only events | Domain events | Audit rows | Mithun |
| docintel | Parse, OCR, tables, structured extraction | Files | CDR, structured requirements | Darshan |
| aiengine | LLM extraction, rules, retrieval, compliance | CDR | Requirements, results | Nahyan |
| worker | Lease loop, checkpoint, runner | Jobs | Results | Darshan |
| eval | Regression and benchmarks | Fixtures | Reports | Nahyan, Darshan |

## 10. Background jobs

| Job | Trigger | Next |
|---|---|---|
| parse_document | Document uploaded | extract_requirements when all parsed |
| extract_requirements | Package parsed or analysis started | reconcile_requirements |
| reconcile_requirements | Extraction complete | generate_checklist |
| generate_checklist | Reconcile complete | None |
| index_documents | Evidence uploaded | None |
| assess_eligibility | User request, or new evidence | None |
| map_compliance | User request | None |

## 11. Reliability design

**Job state machine:**

```mermaid
stateDiagram-v2
  [*] --> queued
  queued --> leased: worker leases
  leased --> running: first heartbeat
  running --> succeeded: valid result
  running --> queued: lease expired or retryable, attempt under 3
  running --> failed: non-retryable or attempts exhausted
  queued --> cancelled
  running --> cancelled
  failed --> queued: human retry
```

| Topic | Design |
|---|---|
| Lease | 5 minutes, renewed by a 60-second heartbeat. Expired leases re-queue |
| Retry | Up to 3 attempts, with backoff 1, 5, 15 minutes, only for retryable codes |
| Idempotency | Result keyed by job_id and attempt; replays return the first outcome. Uploads dedupe by hash. Commands take an Idempotency-Key |
| Duplicate writers | A stale attempt's result gets 409 and is discarded |
| Checkpointing | Per stage and chunk; saved on the hub, so another worker can resume |
| Transactions | Business change, audit event and queue insert commit together. Failed audit rolls back the action |
| File and DB consistency | Write file to temp, fsync, rename by hash, then commit the row. A nightly job flags orphans |
| Concurrency | Optimistic locking with a row version, using If-Match; conflicts return 409 |
| Partial failure | Page and chunk failures appear in the coverage report and cannot look complete |

**Failure and recovery:**

```mermaid
flowchart TD
  F[Worker crash, sleep or power loss] --> H[Heartbeat stops]
  H --> E[Lease expires]
  E --> Q{Attempts under 3?}
  Q -- yes --> R[Re-queue with checkpoint]
  R --> W[Any worker resumes]
  Q -- no --> X[Mark failed, alert admin]
  X --> M[Human retry or fix]
  D[Hub crash] --> P[Compose restarts services]
  P --> L[Postgres recovers via WAL]
  L --> O[Open leases expire normally]
  B[Disk loss] --> RS[Restore from latest backup]
```

## 12. Integration diagram

```mermaid
flowchart LR
  subgraph Mock[Team 1 development]
    M[mock-worker] -->|fixtures| API1[API]
  end
  subgraph Real[Team 2 development]
    CLI[tip-intel CLI] --> FX[Fixture PDFs] --> OUT[Golden JSON]
  end
  subgraph Int[Integration]
    API2[API] <--> WR[Real worker]
  end
  C[contracts/] -.validates.-> M & OUT & API2 & WR
```

## 13. Multi-organisation model

R1 runs one organisation per deployment. Every owned table still carries `organization_id` with a Row-Level Security policy, so isolation is enforced and tested from the start. Multi-tenant hosting stays possible without redesign.

## 14. Evolution without rewrites

| Change | Path |
|---|---|
| Better parser or model | New adapter and pack; no contract change |
| More load | More workers; move DB to server |
| Heavy module needs scale | Extract a module behind its existing interface |
| OIDC login | Add a provider to identity |
| Workflow gets complex | Introduce an engine behind workflow; ADR-008 records this trigger |
| Cloud LLM (optional) | Use the same OpenAI-compatible adapter, off by default |
| Larger vector needs | Move retrieval behind its interface |

## 15. Alternatives and trade-offs

- **Direct DB access for workers** would be simpler, but exposes the database across machines and couples teams. Rejected.
- **Redis queue:** one more service and a second state store. Rejected for R1; PostgreSQL leases handle our volume.
- **Separate vector database:** unnecessary at this scale; pgvector keeps organisation filters and transactions together.
- **Trade-off accepted:** the hub is a single point of failure. Backups and fast restore mitigate it. High availability is not an R1 goal.
