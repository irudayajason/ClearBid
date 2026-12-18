# D-012 Compliance: evidence library, mapping, review, scoring and exports (P5)

| Field | Value |
|---|---|
| Date | 30 Nov 2026 |
| Status | Accepted (built and tested with synthetic documents). Not yet run on real product datasheets or company documents: none are available (O-05) |
| Contract | 1.11.0 (minor): optional `reviewed_value`, `oem_state`, `oem_document_version_id`, `stale`, `row_version` on `compliance-result`; `GET`/`POST /company/documents`, `GET /company/search`, `POST /products` (implemented), `POST /tenders/{id}/compliance-runs`, `POST /compliance-results/{id}/review`, `POST /compliance-results/oem`, `POST /tenders/{id}/score-scenarios`, `POST /tenders/{id}/exports/{kind}` (implemented). `map_compliance` jobs carry `subject` and `items` in `input.options` |
| Requirements | FR-14, FR-15, FR-16 (compliance part), FR-26 (documents and search), FR-29, FR-30, FR-37, FR-40; M3 |

## Problem

The platform found what a tender asks for, but not whether we can meet it. Pre-sales wrote the compliance sheet by hand from datasheets, and the stakeholder named the risk: remarks such as "as given in brochure" get bids marked down (R2 1:17:29).

## Decision

1. **Evidence library.**
   - Company and product documents are uploaded without a tender, optionally for a product.
   - PDFs are read by the worker like any document. The hub then cuts the parse into passages of about 900 characters (blocks per page, and table rows), each with its page and box.
   - Passages are indexed with PostgreSQL full-text search (`evidence_chunk`, GIN index).
   - Library search uses `websearch_to_tsquery` and returns the page and a highlighted snippet.
   - Embeddings (pgvector) are left for E-06 and E-07; lexical search is the baseline they must beat.
2. **Mapping is a worker job (`map_compliance`).**
   - For each current requirement in the chosen categories (default technical, scope, bill of material), the hub retrieves up to four passages from the subject's documents, ORing the requirement's distinctive words and ranking with `ts_rank_cd`. It queues the job with them.
   - The worker downloads the subject's PDFs (lease-bound) to check quotes, then decides each item in order:
     1. **Numbers by code.** A quantity with a unit in the requirement is compared exactly with the same unit in a verified passage: 32 GB meets "at least 16 GB"; 200 CC never meets 2000 CC.
     2. **The local model as judge.** It must name a passage and copy a quote. The quote must be found in that passage and on the PDF page, or the answer is discarded. A "supports" whose quote does not show the required number becomes partially compliant.
     3. **Otherwise insufficient evidence**, with the closest verified passage attached for the reviewer, never as proof.
   - Every result needs review. Confidence is computed, never asked of the model.
   - The hub refuses a compliant result without a verified quote.
3. **Review and OEM sign-off.**
   - Pre-sales and managers approve, correct (status or remark, with a reason) or reject. Each review writes a feedback record for P7.
   - A newer mapping supersedes the old result. The review carries over when the status and first quote are unchanged.
   - A result whose requirement was superseded shows as stale (Document 07 section 7).
   - OEM sign-off: request it on several results. Confirm it by linking the OEM's reply, a document of type `oem_confirmation` in the tender (an immutable version). Without one, the item stays pending (FR-37).
4. **Scoring (FR-29).** Pure arithmetic from Document 05 C8.
   - QCBS: S = (Clow/C) × X × 100 + (T/Thigh) × (1 − X) × 100. L1 ranks by price.
   - It gives the highest price at which our bid ranks first.
   - A calculation needs a scoring requirement a person has approved or corrected; an unverified rule gets 409.
   - Golden test: the RFP p.35 example (marks 75, 80, 90; rates 120, 100, 110; X 0.30) gives 83.3, 92.2, 97.3.
5. **Exports (FR-30, FR-40).**
   - The compliance sheet (XLSX or DOCX) is in tender order, with response, remark, evidence file, page and quote. Unreviewed rows are marked DRAFT, or left out with `only_reviewed`.
   - Remarks are checked against banned phrases ("as given in brochure", "noted", "will comply", "to be confirmed" and others). Each one is a warning in the file and counted in `X-Export-Warnings`.
   - The JSON bundle holds the tender's contract objects and is validated against the schemas before it is sent.
   - Every export is audited.

## Consequences and limits

- **Accuracy is not measured.** M3's claims need real datasheets and labelled compliance items (FR-14 acceptance, NFR-11 false-compliant rate). The tests prove the rules, not the recall.
- **Lexical retrieval misses paraphrases.** For example, "SSO" against "single sign-on" with no shared words. The reviewer sees "No evidence", never a false "Complied".
- **The response codes are C, PC and NC.** A tender with its own scheme (yes/no, or C/D/N) needs a mapping at export time; not built yet.
- **Table A gives 88 of 90 rows (KI-25),** so the sheet for the BoB tender would miss 2 rows until that is fixed.

## 10 Dec 2026 update

- The worker saves mapping rows in small checkpoint batches. The hub merges batches for the current attempt and commits the visible results when the job succeeds.
- Company mapping searches the tender's linked company files when present, otherwise the organisation's indexed company library. Evidence shows the read state per file. Compliance shows the job state and saved results.
- Company runs can target technical and scope requirements or eligibility and bid papers. A shared unit alone cannot establish an administrative requirement. Eligibility in the decision brief still uses verified company records.
- Compliance checks the configured local model before using it. If the default local model is unavailable, it tries usable installed alternatives. The worker can set `TIP_COMPLIANCE_MODEL` to select a particular local model. Existing remote compliance settings govern any external calls.
