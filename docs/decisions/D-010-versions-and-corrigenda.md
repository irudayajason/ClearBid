# D-010 Document versions and corrigenda (P4-04)

| Field | Value |
|---|---|
| Date | 30 Nov 2026 |
| Status | Accepted (built and tested). Not yet run on a real corrigendum: none is available (the BoB addendum is listed as missing in `registers/SOURCE_REGISTER.md`) |
| Contract | 1.9.0 (minor): new schema `amendment`; optional `amendments` in `job-result`; optional `amended_by` on `extracted-requirement`; `GET /tenders/{id}/amendments`, `POST /amendments/{id}/acknowledge`, `GET /document-versions/{id}/changes` |
| Requirements | FR-22 (versions, supersession, affected items), FR-38 (date history), KI-34 |

## Problem

A tender changes after release. A corrigendum amends clauses and dates, and a buyer can issue a new version of the RFP. Before this decision:
- the app kept every upload but treated each version as a separate document, so items of the old and new version were both current;
- a corrigendum was read like any document, and nothing linked its amendments to the items they change;
- which document wins after a corrigendum (KI-34) was undecided.

## Decision

1. **A newer parsed version supersedes the older ones.** When a document has several versions, the items of the latest *parsed* version are current. Requirements, checklist items and amendments of older versions are flagged `is_superseded` with `superseded_by_version`, never deleted. Until the new version is parsed, the old items stay current.
2. **The difference is listed.** `GET /document-versions/{id}/changes` compares the latest run of the two versions:
   - same text: unchanged;
   - similarity 0.75 or more: changed;
   - otherwise added or removed.
   An item reviewed in the old version is shown as "was reviewed; review again".
3. **Corrigenda are read by fixed rules, no model** (`docintel/corrigendum.py`). It finds:
   - tables with an existing and an amended column, plus page, clause and serial columns when present;
   - "Clause X shall be read as …" sentences;
   - date extensions ("last date … extended to 15.03.2026 at 3:00 PM").

   The amended text is the quote. It must be found in the page's text layer, or the amendment is dropped and counted.
4. **The hub links each amendment to the requirements it touches.** It does this whenever items or amendments change. The links are:
   - similar existing text, score 0.6 or more;
   - the same clause number in the item's heading path;
   - the referenced page with similar text;
   - the referenced page alone, shown only as "on the referenced page".

   Items from the corrigendum itself are never linked.
5. **Nothing is applied automatically; this answers KI-34 for amendments.**
   - The original item keeps its text and shows "Changed by a corrigendum" with the amended text.
   - A reviewer marks each amendment read.
   - A date change can move the tender's date only when a person chooses "Mark read and use this date". The old and new dates are audited (`tender.date_change`), which is the date history of FR-38.
   - The conflict check still never picks a winner (D-006).

## Also in P4-04 (no contract change)

- **KI-11.** The text layer is read once per file and reused by triage, the coverage guard and the quote checks. It is cached by path, size and modification time.
- **KI-12.** One Docling adapter is kept for the worker's lifetime, so models load once.
- **KI-32.** Number words count in the threshold check: "three years" holds 3. 200 still never equals 2000.
- **KI-28.** Model windows made only of contents lines, cover fragments or addresses are skipped and counted (`skipped_windows`). Any window with a table row, an obligation or criterion word, or a sentence of six or more words is still asked, because feature lists often have no obligation word.

## Consequences and limits

- Accuracy on real corrigenda is not measured, because none is available. The table and sentence layouts come from common Indian tender practice, not from a labelled set.
- Clause matching needs numbered headings (D-004). A corrigendum that names a clause by title only is linked by text or page, or not at all; the UI says so.
- KI-25 (Table A gives 88 of 90 rows) is still open. It needs the real RFP and is not affected by this decision.
