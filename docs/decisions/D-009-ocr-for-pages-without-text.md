# D-009 OCR for pages without a text layer

| Field | Value |
|---|---|
| Date | 29 Nov 2026 |
| Status | **Dormant** (29 Nov 2026). Built and tested the same day, then switched off at the user's request: the stakeholder confirmed OCR is not needed now, and it costs about 30 s a page. Switch on with `TIP_OCR=1` on the worker |
| Contract | 1.8.0 (with D-008): optional `ocr_pages` on the coverage response; meaning of `text_source` `ocr` and `ocr_fuzzy` |
| Evidence | A GeM bid saved through "Microsoft: Print To PDF" (8 pages) had no text at all: every letter was a drawn shape. The app read nothing. KI-04, stakeholder question Q1 |

## Current state (29 Nov 2026)

- OCR is **off by default**. Pages with no text layer are reported as not read, as before D-009, and the portal says OCR is switched off.
- The code stays: the Docling OCR option, the pipeline step, `check_texts`, `mark_ocr_sources`, the OCR-tolerant GeM rules, `ocr_pages` on the coverage response, and the tests (`intelligence/tests/test_ocr.py`).
- **To reconnect:** start the worker with `TIP_OCR=1`, then upload the document again. The "Read again" button was removed with the switch-off.

## Problem

OCR was deferred (SF-09). A page with no text layer was reported as "needs OCR" and not read. This covers scans and printed-to-PDF files. A whole tender could arrive that way.

## Decision

1. **Pages with no text layer are read with Docling plus RapidOCR, full page.**
   - Docling's layout and table models still run, so a GeM bid's label/value table comes back as a table, not as loose lines.
   - Pages with a text layer are never OCR'd.
   - `TIP_OCR=0` turns OCR off.
2. **What an OCR page is marked with:**
   - `text_source` `ocr`, page score 0.7;
   - it is no longer flagged `no_text_layer` or listed in `failed_pages`.
   - A page OCR finds nothing on keeps both.
3. **Quotes on OCR pages are checked against the recognised text**, because there is no text layer to check against. Every quote on such a page is at most `ocr_fuzzy` ("Close match on a scanned page: check carefully").
4. **GeM bids read by OCR:**
   - Labels can carry junk where the Hindi was. The English label comes first.
   - The bid number and date tolerate junk before the value.
   - A field not found on an OCR'd bid says "not found… read by OCR, so check the page", with `needs_review`. It does not say "not stated", because OCR can lose a cell.
5. **The portal shows it** (when on):
   - "All N pages read by OCR… check quotes against the page; Hindi text is not read";
   - a **Read again** button on any document with unread pages. Documents parsed before OCR can be read again without a new upload.

## Measured on the printed GeM bid (29 Nov 2026, RTX 4050 laptop)

- All 8 pages read: 80 text blocks and 14 tables.
- Time: 213 s of OCR in a 272 s parse, about 27 s a page. The OCR itself runs on the CPU (onnxruntime CPU build).
- GeM fields: 14 of 19 found, all `ocr_fuzzy`. These include the bid number, dates, EMD (2,00,000), ePBG (5%) and minimum turnover (200 lakh). MSE and startup relaxation were lost: Docling dropped the "No" cell. Both are now shown as "not found… check the page".
- 13 requirement candidates from the rules.
- English text reads well (mean OCR confidence 0.96 on page 1). **Hindi is not read**: the installed OCR model knows English and Chinese, so Hindi comes out as junk characters.

## Consequences and limits

- About 30 s a page means about 1.5 hours for a fully scanned 200-page RFP. A GPU OCR build (onnxruntime-gpu) or a smaller render scale would cut this. That has not been tried yet.
- Hindi is not supported. A bilingual tender's English half is read; a Hindi-only tender is not.
- Accuracy on scanned pages is not measured. It needs labelled scanned tenders.
