# D-007 Requirement context, buyer terms, and the bid checklist

| Field | Value |
|---|---|
| Date | 26 Nov 2026 |
| Status | Accepted (developer decision, P4-03; reversible before R1) |
| Contract | 1.6.0 → **1.7.0** (minor, additive) |
| Evidence | A random read of 37 stored items on 26 Nov 2026: roughly half were real bidder requirements. FR-31 and FR-32 (checklist, "the 18 Annexure 01 items appear with status"; progress with one-click status) |

## Problem

On the Bank of Baroda RFP, the requirement list read like "every paragraph", for four reasons:

1. **List items lost their lead-in.** "The bidder shall deliver, at a minimum:" followed by bullets became bare items such as "Approved Project Management Plan.".
2. **The buyer's own terms were listed as requirements.** These include "Bank reserves the right…", notice addresses and merger clauses.
3. **Model-only items took the model's "mandatory" label.** 722 of 750 did, though only 41 had an obligation word in them.
4. **The RFP's running header was read as text.** "RFP for Selection of Vendor…" appears on every page.

There was also no checklist of what to submit.

## Decision

1. **Context, from the parse, not from the model:**
   - **Lead-ins.** A list item, or a table row, whose nearest preceding text ends with ":" gets that text as its lead-in, within the same section.
     - The requirement's `text` becomes "lead-in + item".
     - It carries **two sources**, the item and the lead-in, each verified against the PDF.
     - Modality comes from the item's words, then the lead-in's words. Otherwise it is `unknown`.
   - **Running headers and footers.** A line that repeats on five or more pages is skipped by the rules, and model items quoting it are dropped.
   - **Headings.** Model items that quote a heading are dropped.
2. **Buyer terms are kept but marked `informational`.** This covers clauses whose subject is the buyer's right or liability, notices and addresses, merger and amalgamation clauses, and definitions.
   - They stay searchable for legal review.
   - The requirement list hides them by default.
3. **The model never sets `mandatory` on its own.** Its label is used only to lower an item to `informational`. This applies to the "never guess mandatory" rule in Document 05, which now covers the model too.
4. **Bid checklist (FR-31), found by rules and quote-verified:**
   - **Bid documents.** Numbered rows of a submission table: a table under a lead-in or heading about what the bid must contain, with a column naming the form or annexure.
   - **Eligibility proofs.** The "supporting documents" column of the eligibility table, with the criterion each one proves.
   - **Money.** EMD and ePBG from the GeM bid's own fields.

   Each item has an exact name, the form it uses, its sources, a status (`pending`, `in_progress`, `done`, `not_applicable`) and a free-text owner.
5. **Checklist persistence (FR-32):**
   - Hub table `checklist_item`, with RLS.
   - A newer run on the same document version supersedes older items. Rows are never deleted.
   - Status and owner carry over by group and name.
   - Updates are audited (`checklist.update`). The new permission `checklist.update` goes to bid desk, presales and manager.
6. **Contract 1.7.0 (additive):**
   - schema `checklist-item`;
   - optional `checklist` array in `job-result`;
   - `GET /tenders/{id}/checklist`;
   - `POST /checklist-items/{id}` with `{status?, owner?}`.
7. **Model answers can be cached by the worker.** The cache key is the model, the instructions and the window text, so post-processing can be re-run in minutes instead of 40. Answers are deterministic (temperature 0, fixed seed), so a cached answer is the answer the model would give. A changed prompt or window misses the cache.
   - The cache is **off by default** and switched on with `TIP_ANSWER_CACHE=<folder>`.
   - It holds quotes from tender text, so it is the one thing that outlives a job; the worker otherwise deletes every tender file after each job. Delete the folder when you are done.

## Effects

- Components move to `obligations` 0.3.0, `model_pass` 0.2.0 and `checklist` 0.1.0.
- The requirement list shows bidder requirements by default.
- A new Checklist tab shows progress.
- Files:
  - `contracts/*`, migration `0005`;
  - `routers/core.py`, `routers/worker.py`, `security.py`;
  - `intelligence/docintel/{context,checklist,obligations}.py`, `aiengine/{windows,extract}.py`, worker;
  - the web workspace.

## Not decided here

- **Corrigendum handling (FR-22)** moves to P4-04. No real corrigendum is on file (the BoB addendum is listed as missing in `registers/SOURCE_REGISTER.md`), and which document wins is the user's call (KI-34).
- **The owner is free text, not a user account.** Assignment to users can come with the task tracker.
