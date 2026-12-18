# Stakeholder demo, 26 Nov 2026: click path and what to say

About 15 minutes. Everything shown is the real Bank of Baroda tender (RFP 214 pages, GeM bid, pre-bid replies), read on this laptop. No cloud service is used.

## Before the meeting (10 minutes)

1. Start Docker Desktop and wait for it to be ready.
2. From `tender-platform-docs`, start the database and hub:

```bash
docker compose -f deploy/compose.yaml --profile mock up -d db api
```

3. Start the web app:

```bash
npm --prefix apps/web run dev
```

4. The worker and Ollama are needed only for uploading or for live checks during the demo. The commands are in `PROJECT_CONTEXT.md` section 6.
5. Open http://localhost:5173 and sign in with the reviewer login from `deploy/.env`.

## Click path

| Step | Click | What it shows | What to say |
|---|---|---|---|
| 1 | Home page | Portfolio: live tenders, requirements still to review, open conflicts, next closing date, one row per tender | "Every bid in one place: when it closes, how much has been checked, and what the documents disagree about." Test tenders are archived; *Show archived tenders* brings them back |
| 2 | The tender | **Overview**: key facts from the GeM bid, conflicts, requirement counts, requirements by category, rejection risks, documents to attach | "One minute to understand a 200-page tender." |
| 3 | A key fact, e.g. *₹12 crore* | Opens the GeM bid on its page with the value boxed | "Every number comes with its page. Nothing is shown that we cannot point to." |
| 4 | **Conflicts** tab | MSE and startup relaxation: the GeM bid says **No**, RFP p. 77 says **₹7.50 crore** for MSEs and startups | "This is the kind of mismatch that costs bids. It was found by fixed rules, not AI, and every quote was found in the PDF." |
| 5 | *Show in document* on the RFP row | RFP p. 77 with the turnover row boxed | |
| 6 | Set *Raise as a pre-bid query*, write a note, *Save* | Status changes; recorded with the reviewer's name in the audit trail | "Settling it is a recorded decision, not a sticky note." |
| 7 | *What was compared* table | 9 facts: 5 agree, 2 differ, 2 not stated in the RFP | "We show what agreed too, so you know what was checked." |
| 8 | **Overview**, a category bar (e.g. *Eligibility*) | **Documents and requirements** tab, filtered list beside the page | |
| 9 | A requirement | Its page with the sentence boxed; quote, how it was verified, review buttons | "Approve, correct or reject. The original is never overwritten." |
| 10 | *Found by* filter | Rules and model 906, model only 750, rules only 210 | "Two independent readers. Where both agree, confidence is higher." |

## Be straight about these

- **Accuracy is not measured yet.** It needs about two days of a person labelling RFP pages 21-33 and 76-80. Until then, no percentage is claimed. Every item is a candidate until reviewed.
- **The 750 model-only items** mostly have no "shall" or "must" (technical and scope list items). Some are real requirements and some are not; the labels will tell.
- **"May reject the bid" (22 items)** is shown only where the text itself says rejected or disqualified. Eligibility criteria are often disqualifying without saying so; that needs review.
- **Speed:** reading and the rules take about 3 minutes for the 214-page RFP. The optional local-model pass took about 40 minutes uncapped, and longer at reduced CPU.
- **The conflict check covers 9 facts** that the GeM bid states in fixed fields. Other disagreements (scope, SLA) need the model; that is planned.
- **This tender closed on 20 Jul 2026**, so the dashboard says "Closed 128 days ago" and shows no upcoming closing date. That is real, not a fault.

## Questions to take away

- Q1: is OCR for scanned pages needed in R1?
- Q2: what may go to a remote AI provider, if anything?
- Q3: one installation per company, or hosted?
- The R1 scope cut (O-02), and hours per week (O-13).
- The company documents needed for SF-01, SF-04 and SF-05 (O-05, Q5, Q10).
