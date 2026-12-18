# Source Register

Date: 2 November 2026. Paths are relative to `D:\Government Tender Analysis`.

| ID | File | Format | Opens? | Analysis status | Notes |
|---|---|---|---|---|---|
| S-A | `SRS v0 prepared before 1st Meeting/Government_Tender_RFP_Automation_SRS_Draft_v0.1.md` | Markdown | Yes | Read in full | Source A |
| S-B1 | `Meeting Recording Translated to text-.../FirstMeertingTranslated.md` | Markdown | Yes | Read in full | Heavy speech errors, no timestamps |
| S-B2 | `Standard recording 2 - Transcription.pdf` | PDF, text | Yes | Read in full | **New since Phase 1.** Same meeting, cleaner, with timestamps. Speaker labels shift around 1:00:00, so speaker numbers are unreliable. Primary citation source (R2 mm:ss) |
| S-B3 | `.../Points taken during 1st Meeting.md` | Markdown | Yes | Read in full | Handwritten notes; some terms unreadable |
| S-C1 | `Material Given By Manager.../GeM-Bidding-9532432-29-25.pdf` | PDF, 7 pp | Yes | Read in full | Text layer; broken Hindi |
| S-C2 | `.../Gem Bidding_10092026.pdf` | PDF, 7 pp | Yes | Read visually | No text layer |
| S-C3 | `.../RFP-DPDP-29-25.pdf` | PDF, 214 pp | Yes | **Partly read.** Full: pp.1-52, 72-80, 96-97, 100-110, 130-143, 146-147, 159-167, 180. Keyword scan: the rest | Task T-006 finishes this before labelling |
| S-C4 | `.../Prebid-clarifications-28-10.pdf` | PDF, 90 pp | Yes | All 1,016 rows processed by script; substantive rows read | Names at least one bidder |
| S-C5 | `.../Mail sent by manager.md` | Markdown | Yes | Read in full | Requests project plan and EmbeddingGemma 2 study |
| S-D | Phase 1 baseline: `Government Tender Intelligence – Project Knowledge Baseline (Phase 1).md`, and [the doc](https://claude.ai/artifact/5No8nXJy7Kj9HdznLRe1Wm) | Markdown | Yes | Authored in Phase 1 | No separate project plan or architecture notes exist. No experiments have been verified beyond Phase 1 extraction observations |

**Update 3 November 2026 (P0):** a page-by-page check found a text layer on all 214 RFP pages, so S-C3 is not scanned; "keyword scan" above means those 114 pages were not read in full. GEM-SIDBI (S-C2) is the only image-only document. Details: `docs/DATASET_AND_LABELLING_PLAN.md`.

**Missing or unavailable:** addendum to the BoB RFP; SIDBI RFP; 7 linked GeM attachments; GTC and SLA texts; NeGD BRD; goods tenders; scanned tenders; product datasheets; completed bids; company evidence samples; hardware details for Jason, Mithun and Nahyan; the 20 to 30 tenders the stakeholder offered.

**Corrections to Phase 1 from S-B2:**

- ISRO is mentioned in the meeting, so it is not untraceable. Still absent from the transcripts: 90 to 95% automation, 194 items, SQL Server, 200 vs 2000 CC, Microsoft models. These may come from an earlier session.
- "A distributor like us" is confirmed at R2 46:29.
- The manager says "I want this process happening locally" at R2 13:39.
- Compliance can reach 500 to 600 lines (R2 1:17:49) and several thousand lines for multi-product tenders (R2 52:27).
