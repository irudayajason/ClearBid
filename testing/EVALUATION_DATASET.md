# Evaluation Dataset Plan

Owner: Nahyan, with Darshan. Status: not yet created.

## Target composition

| Set | Tenders | Purpose |
|---|---|---|
| Seed | BoB package, SIDBI bid | Golden tests now |
| Dev | 20 to 25 varied | Tuning |
| Locked test | 10 to 15, including 10 from one buyer if available | Release metrics only |
| Product evidence | 10 products with public datasheets | Retrieval and compliance |
| Company evidence | Synthetic company with fake POs and certificates | Eligibility |

Spread by buyer type (central, state, PSU, bank, DRDO-type labs), category (goods, software, services), length (20, 50, 200+ pages) and document quality. Collecting these is a stakeholder instruction (R2 1:31:12).

## Label schema

Labels use `extracted-requirement` and `compliance-result` fields, plus `page`, `quote` and `labeller`. Store in `eval/labels/<tender>/<version>/`.

## Process

1. Darshan or Nahyan pre-labels from a read of the document, never from model output alone.
2. A second person labels independently for 20% of pages.
3. Disagreements are adjudicated and logged.
4. The set gets a version tag and hash.
5. Changes need a changelog entry.

## Guardrails

- Only human-verified records enter the dataset (BR-11).
- Remove bidder names and personal contact details from shared samples.
- Tenders that are public may be stored; client or company data stays private.
- The locked test set is opened only at release gates.
