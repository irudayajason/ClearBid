# M1 Sign-off: Vertical Slice

| Field | Value |
|---|---|
| Milestone | M1 (Document 10 section 5): "Real worker: upload GEM-BOB, extract metadata, display, correct, persist"; acceptance "one tender end to end" |
| Phase | P3 Vertical slice |
| Date | 17 November 2026 |
| Prepared by | AI assistant, for the implementation owner |
| **Verdict** | **M1 demonstrated end to end, with two items open: the GEM-BOB ground-truth labels and version control.** It is not a stakeholder approval; there is none (T-002) |

## 1. What was demonstrated

| M1 element | Demonstrated | Evidence |
|---|---|---|
| Upload | Uploads through the web app's upload button, validated, stored immutably by hash | Playwright `apps/web/e2e/m1.spec.ts` (clicks the real button); `test_documents_and_audit.py` |
| Real worker | The GPU worker leases the job, downloads only what its lease allows, parses with Docling plus the coverage guard, and survives being killed | P3-01: `experiments/results/P3-01/20261110T123714Z/`, `P3-01-kill/20261110T125518Z/` |
| Extract metadata | 17 GeM fields from GEM-BOB, deterministic, each quote verbatim in the PDF text layer, each box on its text; estimated value "not stated"; the scanned SIDBI bid invents nothing | P3-02: `experiments/results/P3-02/20261115T160259Z/` (`acceptance.json`, `box_check.json`) |
| Display | Fields listed with status, progress count, evidence viewer with page and highlight, coverage line per document | P3-04 browser run; Playwright |
| Correct | Approve, correct or reject with reason; the original is never overwritten; If-Match against lost updates; viewers read-only | P3-03: `experiments/results/P3-03/20261115T162911Z/`; P3-04: `experiments/results/P3-04/20261115T171824Z/` |
| Persist | Correction survives reload and re-parse (carry-over), with an audit event and a feedback record | P3-03 acceptance 1, 2 and 4; Playwright reload step |
| Repeatable | The whole journey runs as one browser test: passed 3 times against the real GPU worker and once against the mock worker on 17 Nov 2026 | `npm run e2e` in `apps/web` |
| Contract | Contract v1 frozen at 1.3.0 with every finding decided | `docs/decisions/D-003-contract-v1-freeze.md` |

## 2. Test totals at sign-off

API 41 (real PostgreSQL), intelligence 30, web 11, browser 1 journey, consistency check, repository rules, 8 negative contract examples. See `IMPLEMENTATION_LOG.md` for the final run.

## 3. Open items (M1 is not complete without them)

| Item | Why it matters | Who |
|---|---|---|
| **GEM-BOB labels** (P3-02 criterion 2) | Without a human reading of the PDF there is no independent check that the 17 values are right; the system's quotes match the PDF, but a mis-paired label and value would still match | You, about 30 minutes: `eval/labels/BOB-DPDP/0.2.0/gem_metadata.csv`, then `experiments/p3_02_acceptance.py` |
| **Version control** (P3-00) | All of this exists only in one folder on one laptop (KR-01) | You decide INT-01 and O-14 |

## 4. Known issues accepted for M1

KI-04 (OCR deferred; scanned pages are reported, not read), KI-08 (no attempt on heartbeats), KI-11 and KI-12 (parsing slower than it should be), KI-13 (cold-start variance), KI-15 (block-level boxes for some fields), KI-18 (rejections not carried over), KI-19 (only requirements can be reviewed), KI-21 (garbled pages start at low confidence). None stops the M1 journey.

## 5. Not part of M1

Full RFP requirement extraction, conflicts, the checklist (P4); company repository and retrieval (P5a); go/no-go (P6a); stakeholder approval of anything.
