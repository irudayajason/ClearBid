# Invalid contract examples

Each file must be rejected by its schema. Name: `<schema>.<case>.invalid.json`. Checked by `tools/check_contract_examples.py`.

| File | Rule it proves |
|---|---|
| `compliance-result.compliant-without-evidence.invalid.json` | "Compliant" needs at least one evidence reference |
| `evidence-reference.missing-quote.invalid.json` | Evidence always carries a quote |
| `evidence-reference.page-zero.invalid.json` | Pages start at 1 |
| `extracted-requirement.unknown-modality.invalid.json` | Modality comes from a fixed list |
| `extracted-requirement.unknown-extractor.invalid.json` | `found_by` names only `rules`, `model` or `gem_fields` (1.5.0, D-005) |
| `processing-job.attempt-over-limit.invalid.json` | At most three attempts |
| `canonical-document.bad-schema-version.invalid.json` | Versions are semantic (x.y.z) |
| `tender.bad-uuid.invalid.json` | IDs are real UUIDs (format check, CR-1) |
| `processing-status.bad-date-time.invalid.json` | Times are RFC 3339 (format check, CR-1; needs rfc3339-validator) |

Add a case here whenever a schema gains a rule.
| `tender.bad-archived-at.invalid.json` | `archived_at` is a date-time or null (1.6.0, D-006) |
| `document-summary.fact-without-quote.invalid.json` | A fact from the fast lane always carries the line it was read from (D-016) |
