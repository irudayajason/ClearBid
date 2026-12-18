# Test Fixtures

Real samples stay outside the repository unless cleared. `fixtures/` holds small extracts and synthetic files.

| ID | File | Purpose | Owner |
|---|---|---|---|
| FX-01 | `fixtures/pdf/gem_text.pdf` (GEM-BOB) | Text layer, broken Hindi | Darshan |
| FX-02 | `fixtures/pdf/gem_notext.pdf` (GEM-SIDBI) | No text layer | Darshan |
| FX-03 | `fixtures/pdf/rfp_eval_pp21-33.pdf` | Evaluation and Table A | Darshan |
| FX-04 | `fixtures/pdf/rfp_elig_pp76-80.pdf` | Eligibility | Darshan |
| FX-05 | `fixtures/pdf/prebid_pp1-5.pdf` | Excel-origin table, merged-word risk | Darshan |
| FX-06 | `fixtures/pdf/rfp_full.pdf` | 214-page performance | Darshan |
| FX-07 | `fixtures/pdf/corrupt.pdf`, `encrypted.pdf`, `zipbomb.zip`, `traversal.zip` | Negative tests | Darshan |
| FX-08 | `fixtures/pdf/injection.pdf` | Prompt injection | Nahyan |
| FX-09 | `fixtures/product/datasheet_200cc.pdf` | Numeric misread scenario | Nahyan |
| FX-10 | `fixtures/company/acme/` | Synthetic company evidence | Nahyan |
| FX-11 | `fixtures/golden/cdr/*.json` | Expected CDR for team 2 and mock worker | Darshan |
| FX-12 | `fixtures/golden/requirements/*.json` | Expected requirements | Nahyan |
| FX-13 | `fixtures/golden/compliance/*.json` | Expected results | Nahyan |
| FX-14 | `contracts/examples/*.json` | Contract examples | Joint |

The mock worker returns FX-11 to FX-13, so Team 1 can build the full UI with no AI.
