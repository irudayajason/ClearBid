# P4-01 Model requirement pass (local Gemma), plan

Started 18 Nov 2026. Phase P4 (milestone M2). Decision: D-005.

## Goal

Every page of a parsed tender document goes through Gemma 4 E4B in section-aware windows. Each requirement it reports is kept only if:

- its quote is found in the text unit it cites and in the PDF text layer;
- its numbers are in that quote.

The kept items are merged with the rule candidates (D-004), each marked with who found it.

## Steps

| # | Step | Done when |
|---|---|---|
| 1 | Contract 1.5.0: worker read of a stored parse, `found_by`, migration 0003 | API tests for the lease rule and the round trip pass; examples validate |
| 2 | `aiengine/windows.py`: text units (paragraphs, list items, table rows) from the canonical document, in reading order, numbered, grouped into windows of about 6,000 characters. Windows break at top-level sections where possible, have 15% overlap and carry the section path | Unit tests: every unit appears in some window; no window over the limit except a single oversize unit |
| 3 | `aiengine/extract.py`: prompt, JSON schema, validation chain, merge with rules | Unit tests with a fake model: invented quotes dropped, wrong unit dropped, numbers checked, overlaps merged, confidence computed |
| 4 | Worker `extract_requirements` handler: reads the stored parse, a checkpoint after every window (resume after a restart), progress per window | Worker tests with a fake hub and a fake model |
| 5 | Run on the BoB RFP, GeM bid and pre-bid file | Job succeeds; time, windows, items kept and dropped recorded in `experiments/reports/P4-01.md` |
| 6 | Workspace: "Check with the model" per document, progress, "found by" on each item, a filter for model-only items | Browser check; e2e still passes |
| 7 | All suites, continuity files | Green; files updated |

## Measures recorded (not accuracy)

- Windows and time.
- Items returned, dropped (quote not in unit, quote not on page, numbers not in quote).
- Merged with rules, model-only.
- Category agreement between model and rules.

**Not claimed:** recall or precision. E-04 needs your labels for RFP pp. 21-33 and 76-80 (`eval/templates/requirement_labels.template.csv`).

## Out of scope

- Conflicts and the checklist (P4-02 onward).
- Remote providers (SF-08).
- OCR (SF-09).
- Pre-bid clarification linking (SF-02).
