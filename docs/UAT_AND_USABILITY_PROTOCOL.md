# User acceptance test and timed usability study (P8)

These need real users and cannot be done by the developer or an AI: Gate 7 (Document 08), T-411 and E-10. This sheet is ready to run. Results go in `experiments/reports/E-10.md` and `docs/UAT_SIGNOFF.md`.

## Before the session

- A stack at the release build, with a backup taken (`deploy/scripts/backup.sh`).
- One account per participant, with the role they hold at work. Administration → Add person.
- A tender package the participants have not seen: RFP, GeM bid, and a corrigendum if one exists.
- Company records filled in: three years of turnover, incorporation date, certificates and two purchase orders.
- A screen recorder and a stopwatch. One observer per participant, who does not help unless the participant is stuck for 3 minutes.

## Timed tasks (E-10)

The baseline is how long the same task takes today by hand. Ask the bid desk for its own estimate before the session.

| # | Who | Task | Done when | Time | Errors / help |
|---|---|---|---|---|---|
| 1 | Bid desk | Create the tender and upload the RFP, GeM bid and corrigendum | All three show "All pages read" | | |
| 2 | Bid desk | Find the minimum turnover and the EMD amount, with the page they are on | Both read aloud with page numbers | | |
| 3 | Bid desk | Review the first 20 mandatory requirements | 20 approved, corrected or rejected | | |
| 4 | Bid desk | Settle every conflict between documents | No conflict open | | |
| 5 | Bid desk | Read the corrigendum's amendments and apply its date change | All amendments marked read; submission date updated | | |
| 6 | Bid desk | Assign 5 checklist items to the pre-sales person, due Friday | 5 tasks on that person's "My tasks" | | |
| 7 | Manager | Read the brief and record go or no-go | Decision recorded with a reason | | |
| 8 | Pre-sales | Map compliance against our product's datasheet and review 10 results | 10 results approved or corrected | | |
| 9 | Pre-sales | Export the compliance sheet and fix any warnings | Excel sheet with no warnings | | |
| 10 | Manager | Approve for submission | Status "Ready to submit" | | |

After each task, ask: "How confident are you that it is right?" (1 to 5). Write down every place the participant hesitated, and their words.

## Acceptance checklist (Gate 7)

Mark each Pass or Fail with the evidence (screenshot or audit event).

- [ ] Every page of each document was read, or unread pages are listed (FR-02, P3).
- [ ] Every requirement shown has a quote that is on its page (evidence or abstain).
- [ ] A correction never overwrites the original; the history shows both (FR-16).
- [ ] The MSE turnover conflict shows both documents' values (FR-24, M2).
- [ ] A corrigendum's amendments are linked to the items they change; the old version stays viewable (FR-22).
- [ ] Eligibility shows "No data" where the company has no record, never "Met" (FR-27).
- [ ] A go is refused while a critical conflict is open (FR-25, FR-28).
- [ ] "Complied" always shows a quote from our document (FR-14, FR-15).
- [ ] The compliance sheet lists rows in tender order and warns on "as given in brochure" (FR-30).
- [ ] A viewer cannot change anything; a refused action appears in the audit (FR-19).
- [ ] A closed tender cannot be edited and can still be found (FR-21).
- [ ] A backup restores on a second machine with identical counts (NFR-12).

## Sign-off

| Role | Name | Date | Result | Conditions |
|---|---|---|---|---|
| Bid desk | | | | |
| Pre-sales | | | | |
| Manager | | | | |
