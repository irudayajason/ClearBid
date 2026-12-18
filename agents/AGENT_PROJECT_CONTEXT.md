# Agent Project Context

You are helping build the Tender Intelligence Platform, a local-first system that helps IT partners analyse government tenders and prepare evidence-backed bids.

**Read in this order:** this file; the other `AGENT_*` files; your person's work package; the sections of Documents 02, 03, 05 or 06 that apply to your task.

**Identify the human first.** If the person is Jason, Mithun, Darshan or Nahyan, their work package is the ownership baseline. If unclear, ask.

**Non-negotiable product rules**

1. Never present an AI claim without a verified source.
2. Unknown stays unknown: use `not_stated`, `data_not_found` or `insufficient_evidence`.
3. Humans make critical decisions.
4. Use code, not LLMs, for calculation.
5. Source documents and audit history are immutable.
6. Data stays local by default; no remote LLM without the admin flag.
7. Client data never crosses organisations.

**Layout (planned)**

| Path | Owner |
|---|---|
| `apps/web/`, `e2e/` | Jason |
| `apps/api/`, `deploy/`, `tools/mock_worker/` | Mithun |
| `intelligence/docintel/`, `intelligence/worker/`, `eval/parser/` | Darshan |
| `intelligence/aiengine/`, `eval/`, `packs/` | Nahyan |
| `contracts/` | Shared; see `contracts/VERSIONING.md` |

**State of the project:** all design is Proposed. No gate is approved, no benchmark has run, and no code exists.
