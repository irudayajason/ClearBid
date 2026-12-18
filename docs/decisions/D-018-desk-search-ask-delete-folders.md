# D-018 A simpler bid desk: pipeline tabs, search, questions, trust report, tender delete and company folders

| Field | Value |
|---|---|
| Date | 4 Dec 2026 |
| Status | Accepted for the prototype. Built, unit and hub tests pass. Questions need an AI provider; with only rules the button explains why it cannot answer. |
| Contract | 1.15.0 (minor). New: `DELETE /tenders/{id}`, `GET /tenders/{id}/trust`, `GET /tenders/{id}/search`, `GET/POST /tenders/{id}/chat`, `GET/POST /tenders/{id}/library`, `GET /search`, `POST /company/documents/{id}/category`. `POST /company/documents` takes optional `folder` and `tender_id`. New permission `tender.delete` (manager, administrator). Migration 0013. |
| Requirements | Stakeholder request of 4 Dec 2026: easier screens, an AI chat on the tender's documents, deleting a tender, uploading a company folder sorted by kind, search everywhere, a cleaner administration page, and "can I believe the results?". |

## Research: what other platforms do after a tender is uploaded

Proposal and tender tools agree on one order (Responsive, GovDash, GovSignals, Loopio, Process Street, BidShakti, Tenders Agent, TenderDekho, Sweetspot, Tendrio):

1. Intake: every file of the tender, each one identified (RFP, bid document, corrigendum, pre-bid replies).
2. Read every page, and say which pages could not be read.
3. Shred into requirements, each with its source page and quote.
4. Apply amendments: corrigenda and pre-bid replies change the RFP and win over it.
5. Verify: a person reviews; mandatory and disqualifying items first.
6. Compliance matrix against the company's own evidence, with an owner per row.
7. Go / no-go on eligibility, risk and effort.
8. Submission readiness: checklist, forms, tasks, deadlines.

The platform had every step except a clear order, step 4 being easy to miss, and an honest answer to "was everything read?".

## Decision

1. **Pipeline order.** The tender tabs follow the order above: Steps, Overview, Requirements, Changes, Evidence, Compliance, Decision, Checklist; Conflicts and Tasks are under More. The guided Steps view has seven steps: add documents, read and sort, check results, changes, our evidence, go / no-go, prepare the bid. It does not move past "read and sort" while a PDF is unread, and it stops at "changes" while corrigenda or conflicts are open.
2. **Trust report.** `GET /tenders/{id}/trust` works out, by code only, whether every document and page was read, whether types were detected, how many quotes were found on their page, whether the AI double-check finished on every read document (a finished pass counts even when it found nothing new, as with pre-bid replies; its button starts the pass on the documents still missing it), how much was reviewed, and whether changes and conflicts are settled. Each check is ok, warn, stop or wait with one action button. The worst check is the overall state. Nothing in it is a model's opinion.
3. **Search.** Tender documents are now indexed into `evidence_chunk` like library documents (on first search, and after each read). One box per tender searches every page; a top-bar palette (Ctrl or Cmd + K) searches tenders, requirements, pages and company papers.
4. **Questions (Ask AI).** Up to eight passages of the tender, found by full-text search, go to the provider chosen under Administration with an instruction to answer only from them and quote them. The hub keeps only quotes found in their passage and labels the answer: backed by the documents, not backed, or not in the documents. Every quote opens its page. A remote provider is used only when extraction or summaries may use it. Since contract 1.15.1 every answer starts with one sentence that answers the question directly (`short_answer`: the figure, date, yes or no), and the related details follow without repeating it; if a model leaves the field out, its first sentence is used. Answers are stored append-only in `tender_chat` and audited (`tender.ask`). An answer is never a review and never changes a requirement.
5. **Delete a tender.** A manager or administrator types the title to confirm. A SECURITY DEFINER function removes the tender and everything made from it, including rows the immutability trigger otherwise protects, but only while a transaction-local flag is on and never as the app role. The audit event is written first and is never deleted. Files no other version shares are removed from storage. Archive stays the default; delete is for mistakes and tests.
6. **Company folders.** A whole folder can be dropped or picked. PDF, Word and Excel files up to 100 MB are uploaded three at a time; others are listed as skipped. Each file is sorted by rules (file name 3 points, folder 2, first pages 1) into registration, certificates, financial, experience, OEM, product, legal, people or other, and an expiry date near "valid until" or "expiry" is read from the text. A person can change the category, after which the rules leave it alone. Uploading for a tender also gathers the files for it (`tender_library_link`).
7. **Screens.** Switches instead of checkboxes, segmented controls and chips instead of short drop-downs, cards instead of wide tables (people, compliance), drawers for adding and asking, and lists that render 40 to 60 rows at a time.

## Consequences and limits

- Questions cost an AI call each; with the local model they take tens of seconds on a laptop.
- Search ranks by PostgreSQL full text, not by meaning. Words in other spellings or languages may be missed.
- Category rules are guesses from names and first pages; the list shows them and lets a person correct them.
- A deleted tender cannot be restored. Only the audit record remains.

## Addendum, 7 Dec 2026: a friendlier Ask AI (contract 1.17.0)

Stakeholder feedback: "hi" got a cold "Not in the documents", because a question with no matching passage never reaches
the AI. Now:

- A greeting, thanks, goodbye or "what can you do?" (60 characters at most, matched in full) gets a short warm reply
  written by the hub, with the person's first name and three starter questions. Status `chat`; no AI call, no tender facts.
  A real question that starts with "hi" still goes to the documents.
- The model is asked to write like a helpful colleague and to suggest up to 3 follow-up questions (`follow_ups`), which
  the hub cleans (questions only, never the one just asked).
- "Not found" says so kindly and offers questions to try instead.
- In the panel, passage marks such as [2, 3, 8] become page labels ("p. 12") that open the page; the quotes fold under
  "Where this comes from"; the follow-ups are buttons under the latest answer.

Facts still come only from checked passages; nothing about the evidence rule changes.
