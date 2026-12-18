# Dataset and Labelling Plan (T-005, T-006)

| Field | Value |
|---|---|
| Tasks | T-005 (Nahyan, Darshan; weeks 1-4), T-006 (Darshan; weeks 1-2) |
| Status | **Started: structure, hashes and machine pre-labels exist. Zero human-verified labels.** |
| Date | 3 November 2026 |
| Extends | `testing/EVALUATION_DATASET.md` (composition, guardrails), `testing/FIXTURES.md` |
| Dataset | [`eval/manifest.yaml`](../eval/manifest.yaml), version 0.1.0 |

## 1. Documents available today

| Doc ID | File | Pages | Text layer | Phase 2 reading |
|---|---|---|---|---|
| GEM-BOB | `GeM-Bidding-9532432-29-25.pdf` | 7 | Yes; Hindi parts unreadable on 6 pages | Read in full |
| GEM-SIDBI | `Gem Bidding_10092026.pdf` | 7 | **None on any page** | Read visually |
| RFP-BOB | `RFP-DPDP-29-25.pdf` | 214 | Yes, all pages | 100 pages read in full, 114 keyword-scanned only |
| PREBID-BOB | `Prebid-clarifications-28-10.pdf` | 90 | Yes | All 1,016 rows processed by script |
| **Total** | | **318** | | |

**Not available:** BoB addendum, SIDBI RFP, 7 GeM attachments, GTC and SLA texts, any goods tender, any truly scanned tender other than GEM-SIDBI, product datasheets, completed bids, company evidence. Requested from the stakeholder in O-05 and O-09; A-04 covers the fallback of collecting public tenders.

## 2. What T-006 actually covers

Document 10 calls T-006 "finish reading scanned RFP pages". The page check on 3 November 2026 shows **the RFP has a text layer on every page**: "scanned" there meant "only keyword-scanned in Phase 2". The only image-only document is GEM-SIDBI. T-006 therefore has two parts:

| Part | Pages | Status |
|---|---|---|
| A. Read the 114 RFP pages that were only keyword-scanned, and label them | RFP-BOB 53-71, 81-95, 98-99, 111-129, 144-145, 148-158, 168-179, 181-214 | Page map ready; human reading not started |
| B. Label pages that are hard to read | 7 GEM-SIDBI pages (no text), 6 GEM-BOB pages (garbled Hindi), PREBID-BOB pages 10 and 90, RFP-BOB page 74 | Machine pre-labels ready; human confirmation not started |

**Reading priority for part A** (most requirement language per page, from `rfp_page_map.csv`): scope and integration 111-129; resource qualifications 148-158 (penalties on 153-155); commercial bid 168-174; then SLA and contract terms 187-211; then annexure forms 81-99, 175-186.

## 3. Page triage results (machine pre-labels)

Produced by a deterministic pdfplumber script: character count, CID glyphs, private-use glyphs, images and detected tables per page. **No language model was used**, and no label is verified.

| Doc | No text layer | Garbled text layer | Text layer OK | Pages with tables detected |
|---|---|---|---|---|
| GEM-SIDBI | 7 | 0 | 0 | 4 (ruling lines only, no text) |
| GEM-BOB | 0 | 6 | 1 | 5 |
| PREBID-BOB | 0 | 2 | 88 | 90 |
| RFP-BOB | 0 | 1 | 213 | 48 |

Limitations, recorded honestly:

- "Text layer OK" means characters exist, not that reading order, tables or numbers are correct.
- Every RFP page contains at least one image (probably a logo or watermark); image content was not inspected.
- Table counts come from ruling lines and will over- or under-count; they are not ground truth.
- The garbled threshold (more than 5 CID or private-use glyphs) is a heuristic.

Files: `eval/labels/page_triage/v0.1/page_triage.csv` (318 rows) and `rfp_page_map.csv` (214 rows). Human columns (`human_label`, `labeller`, `topic_label`, `has_requirements`, `verified_by`) are empty on purpose.

## 4. Dataset structure

```text
eval/
  manifest.yaml            tenders, documents, hashes, label sets, version
  CHANGELOG.md             every change to labels or composition
  ADJUDICATION_LOG.md      disagreements and decisions
  templates/               page_labels.template.csv, requirement_labels.template.csv
  labels/
    page_triage/v0.1/      machine pre-labels (this phase)
    <tender_id>/<version>/ human labels: pages.csv, requirements.csv
  sources/                 git-ignored; local copies of PDFs, never committed
  private/                 git-ignored; company or client material
```

IDs: `tender_id` (BOB-DPDP, SIDBI-GEM), `doc_id` (GEM-BOB, RFP-BOB, PREBID-BOB, GEM-SIDBI), `label_id` as `<tender_id>-L<4 digits>`. Versions are semantic; a version is immutable once tagged, and its file hashes go into the manifest.

## 5. Annotation rules

1. **Read the page yourself.** Labels come from a human reading the PDF. Machine or AI output may suggest where to look, but a label copied from it is not ground truth (BR-11).
2. **Quote exactly.** `quote` is copied character for character from the page. Mark OCR-only pages `readability = degraded` or `unreadable`.
3. **One requirement per row.** Split compound clauses ("A and B") into two rows with the same quote.
4. **Modality from the words.** "shall" or "must" means mandatory; "should" or "desirable" means preferred; no obligation word means informational; if unsure, use `unknown`. Never guess `mandatory`.
5. **Numbers as written.** Record the value and unit from the page; do not convert lakh to crore in the label.
6. **Conflicts are labelled, not resolved.** If two documents disagree (for example MSE turnover relaxation), label both and note the conflict.
7. **Not stated stays not stated.** Do not fill a field from general knowledge of tenders.
8. **No personal data.** Do not copy bidder names, phone numbers or emails from PREBID-BOB into labels.

## 6. Adjudication rules

1. Darshan labels parsing and page fields; Nahyan labels requirement fields. Each pre-labels from their own reading.
2. A second person labels 20% of pages independently, chosen at random, plus every page marked degraded or unreadable.
3. Agreement is computed per field. Below 90% agreement on a field, the rule for that field is rewritten and the pages are re-labelled.
4. Disagreements are decided by the person not involved in that label, or by both owners together, and logged in `ADJUDICATION_LOG.md` with the rule applied.
5. The version is tagged only when every disagreement is closed.

## 7. Plan for weeks 1 to 4

| Week | Work | Owner | Output |
|---|---|---|---|
| 1 | Confirm page triage for the 16 hard pages | Darshan | `page_triage.csv` human columns filled |
| 1-2 | Read the 114 keyword-only RFP pages (T-006 part A) | Darshan | `labels/BOB-DPDP/0.2.0/pages.csv` |
| 1-3 | Requirement labels for RFP-BOB eligibility (pp. 76-80) and evaluation (pp. 21-33), the FX-03 and FX-04 ranges | Nahyan | `requirements.csv`, used by E-01 and T-202 |
| 2-3 | Second labelling and adjudication | Both | Adjudication log, tag 0.2.0 |
| 2-4 | Collect public tenders toward the dev set (goods, services, state, PSU) | Darshan, Nahyan | Manifest entries |
