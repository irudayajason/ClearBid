# ARCHITECTURE DECISIONS

Every ADR below is **Proposed**: no gate has approved any of them. "Evidence" means something measured or built, not approval. Full text is in `ADRs/`, generated from `data/extras.yaml`.

## Design-level decisions (ADRs)

| ADR | Decision | Status | Evidence so far |
|---|---|---|---|
| ADR-001 | Modular monolith hub, not microservices | Proposed; built that way | `apps/api/`, a single FastAPI app |
| ADR-002 | Shared hub plus pull-based workers | Proposed; built | Worker API; lease and retry tests pass |
| ADR-003 | PostgreSQL 18 + pgvector; no separate search or object store | Proposed; built (pgvector not used yet) | Compose image `pgvector/pgvector:0.8.1-pg18` |
| ADR-004 | React + FastAPI | Proposed; built | `apps/web/`, `apps/api/` |
| ADR-005 | Contract-first boundary | Proposed; enforced in code | The hub validates every worker result against JSON Schema; contract v1 frozen at 1.3.0 (D-003) |
| ADR-006 | Docling as primary parser, plus a per-page coverage guard with pdfplumber | Proposed; E-01 evidence | Docling dropped text on 5 of 214 RFP pages; the guard is **not built yet** |
| ADR-007 | RapidOCR for pages with no text layer | Proposed; E-02 evidence | 6 of 7 GeM key fields; not yet wired into the CDR |
| ADR-008 | Explicit workflow state machines | Proposed; not built | Only `draft`, `processing` and `analysis_ready` are used |
| ADR-009 | Local LLM through an adapter; Gemma 4 E4B for development | Proposed; E-03 evidence | Fits in 6 GB; about 21 minutes per RFP projected; accuracy unknown |
| ADR-010 | Exhaustive window extraction; retrieval only for evidence | Proposed; E-05 part 1 evidence | Top-20 retrieval reaches only 56% of obligation sentences |
| ADR-011 | Hybrid retrieval with reranking | Proposed; not tested | E-06 and E-07 not run (INT-03) |
| ADR-012 | Versioned intelligence packs | Proposed; not built | |
| ADR-013 | Humans decide critical items | Proposed; a principle | Review service not built |
| ADR-014 | One organisation per install, with RLS as a second defence | Proposed; built | RLS isolation tests pass |

## Implementation decisions taken while building

These are provisional. They are recorded so nobody has to decide them again.

| ID | Decision | Why | Where |
|---|---|---|---|
| IMP-01 | The app connects as `tip_app`, which owns nothing and cannot bypass RLS; each transaction sets `app.org_id` | RLS only protects data if the app cannot bypass it | `apps/api/tip_api/db.py`, migration 0001 |
| IMP-02 | Login, session and worker-token lookups use `SECURITY DEFINER` functions | They run before the organisation is known | Migration 0001 |
| IMP-03 | The hub checks that every ID in a worker result is visible to the organisation | Foreign keys ignore RLS (CR-14) | `routers/worker.py::_visible_versions` |
| IMP-04 | A job's `attempt` is the attempt it is on, starting at 1 | The contract requires attempt >= 1 (CR-9) | `routers/worker.py` |
| IMP-05 | The API validates against the JSON Schemas directly; generated Pydantic models are deferred | Fastest correct path; the standards ask for generated types later | `tip_api/contracts.py` |
| IMP-06 | TypeScript types are generated from the schemas at build time | One source for contracts | `apps/web/scripts/gen-types.mjs` |
| IMP-07 | The database uses host port 55432 | Port 5432 is taken by another PostgreSQL on the development laptop | `deploy/compose.yaml` |
| IMP-08 | The GPU worker runs natively on the laptop, not in Docker | GPU inside Docker is untested on Windows; the architecture allows either | `docs/HARDWARE_INVENTORY.md` H-3 |
| IMP-09 | Error codes `E_UNAUTHENTICATED` and `E_NOT_FOUND` added | Document 06 had no codes for 401 and 404 (CR-11) | `tip_api/errors.py` |
| IMP-10 | The API and mock worker restart automatically; the worker retries while the hub is down | The mock worker crashed after a reboot on 8 Nov 2026 | `tools/mock_worker/__main__.py`, compose `restart` |

## Decisions waiting for you

As the single developer, you make these decisions. Record each one in `docs/decisions/`.

| ID | Question | Recommendation |
|---|---|---|
| INT-05 | Replace the two-team rules (cross-team reviews, two contract approvers) with single-developer rules? | Yes: a self-review checklist on every change, plus a decision record for every contract change |
| CR-15 | Add a worker endpoint for downloading document bytes? | Yes, as contract 1.1.0 (a minor change). P3-01 needs it |
| INT-03 | How to resolve the E-06 and E-07 schedule conflict? | Split Gate 3 into 3a (now) and 3b (during P5) |
| INT-04 | Can Gate 3 close without labels? | No. Label the GEM-BOB metadata in P3 and the RFP eligibility pages in P4 before claiming accuracy |
| O-14 | Which git host? | A private repository on a host you already use, so every device can sync |
| INT-01 | What to do with the nested duplicate folder? | Delete it after one diff check, then rebuild the zip |
