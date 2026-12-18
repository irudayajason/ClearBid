# D-006 Conflicts between documents, dashboard summary, archived tenders

| Field | Value |
|---|---|
| Date | 25 Nov 2026 |
| Status | Accepted (developer decision, P4-02; reversible before R1) |
| Contract | 1.5.0 → **1.6.0** (minor, additive) |
| Evidence | Document 10 M2 test (the MSE turnover conflict shows with both sources); the stakeholder demo on 26 Nov 2026 needs a portfolio view and a clean tender list |

## Decision

1. **Conflicts are found by a deterministic check, not by the model.**
   - `reconcile_requirements` jobs list every parsed document of a tender.
   - The worker reads each stored parse and PDF (D-005 endpoints) and takes the GeM bid's own fields (`docintel.gem_fields`).
   - It looks for the same fact in the other documents: minimum turnover, MSE and startup relaxation, EMD amount, bid validity, ePBG / performance guarantee, past experience, closing date.
   - Every quote is verified against the PDF text layer, as for requirements.
   - When values differ, a `conflict-record` is returned with both sources.
2. **The hub queues the check itself** when the last parse of a tender with two or more parsed documents finishes, if a worker in the organisation can take it. It can also be started from the workspace.
   - A newer check supersedes the open conflicts of an older one: new column `conflict.is_superseded`, rows never deleted.
   - A conflict a person has already resolved keeps its resolution.
3. **Contract 1.6.0 (additive):**
   - `GET /tenders/{id}/conflicts`.
   - `POST /conflicts/{id}/resolution`: status `open`, `resolved` or `raised_prebid`, with a note. Audited; permission `requirement.review`.
   - `GET /dashboard`: one row per tender with counts. These are requirements, reviewed, mandatory, rejection risks, by category, by extractor, open conflicts, documents and parsed documents.
   - Optional `archived_at` on `tender`.
   - `POST /tenders/{id}/archive` with `{archived: bool}`; `GET /tenders` hides archived tenders unless `include_archived=true`.
4. **Tender dates from the GeM bid:** when GeM fields arrive and the tender has no submission or opening time, the hub fills them from `gem.bid_end` and `gem.bid_opening`, audited. A person's value is never overwritten.

## Effects

- KI-19 (conflicts could not be reviewed) is closed for conflicts.
- The browser test archives the tender it creates, so test runs no longer clutter the list.
- Files:
  - `contracts/*`, migration `0004`;
  - `routers/core.py`, `routers/worker.py`;
  - `intelligence/docintel/reconcile.py`, worker;
  - web dashboard and workspace.

## Not decided here

- Corrigendum precedence: which document wins when a corrigendum changes a value. Conflicts are shown; the reviewer decides.
- Model-assisted conflict detection, for facts not covered by the fixed list.
