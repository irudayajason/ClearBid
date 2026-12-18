# IMPLEMENTATION LOG

Newest first. Each entry lists what changed, which files, which checks ran and their results, and what is left. Do not edit old entries; add a new one.

## 2026-12-10 — Compliance recovery and bid workflow

- Four Bank of Baroda mapping attempts exceeded the 1 MB checkpoint request limit. Bounded checkpoint batches now keep requirements resumable. The resumed live run completed and saved 1,291 proposals. All 28 linked simulation PDFs were indexed.
- Evidence now shows indexing status and feeds the tender's company mapping directly. Compliance shows queue, progress, failure and completion, and offers a separate eligibility and bid-paper scope.
- The wizard exposes Evidence and Go / no-go after reading. A go decision enables Prepare bid, which now offers exports and the final-review and submission actions. The live tender's decisions were left untouched. The isolated workflow tests cover critical conflict guards, a no-go, a go, final review and recording a portal reference.

## How to run every check (from `tender-platform-docs`, Docker Desktop running)

The contract tools need `pip install pyyaml jsonschema rfc3339-validator`, and refuse to run without the last one. The M1 browser journey: `npm --prefix apps/web run e2e`, with the hub, a worker and the dev server running.

```bash
docker compose -f deploy/compose.yaml up -d db
```

```bash
cd apps/api && set -a && . ../../deploy/.env && set +a && TIP_OWNER_DSN="postgresql+psycopg://tip_owner:$TIP_OWNER_PASSWORD@127.0.0.1:55432/tip" TIP_APP_DSN="postgresql+psycopg://tip_app:$TIP_APP_PASSWORD@127.0.0.1:55432/tip" .venv/Scripts/python -m pytest tests -q
```

```bash
cd intelligence && ../.venv/Scripts/python -m pytest tests -q
```

```bash
cd apps/web && npx vitest run && npx tsc -b
```

```bash
python tools/check_consistency.py && python tools/check_repo_rules.py && python tools/check_contract_examples.py
```

## 2026-12-07 (evening): one command to run ClearBid; the documents panel names the parser

- **`clearbid.sh` (repository root):** `start` (Docker Desktop if needed, then `db` and `api`, the web portal on 5173 and the document reader, then opens the browser), `stop` (keeps all data), `status`, `logs`. Logs and process ids in `.data/logs`. It reads only `TIP_GPU_WORKER_TOKEN` from `deploy/.env`, so it never sources the file.
- **`CoverageLine.tsx`:** under the page coverage, "Read by Docling 2.145.0 on 4 Dec 2026", from the `parser` and `parsed_at` fields the coverage response already had (contract 1.1.0, so no contract change). The mock returns them; one new unit test.
- **Checks:** web typecheck and 31/31 tests; start, stop and status run twice on this Mac; the new line seen in the mock app. `docling convert` (the Docling command-line tool in `.venv`) turned a sample PDF with a table into Markdown.

## 2026-12-07 (later): a friendlier Ask AI (contract 1.17.0, D-018 addendum)

- Feedback: "hi" got a cold "Not in the documents" because a question with no matching passage never reaches the AI.
- Hub (`assistant.py`, `routers/desk.py`): greetings, thanks, goodbye and "what can you do?" get a warm reply by name with three starter questions (status `chat`, no AI call, no tender facts; a real question starting with "hi" still goes to the documents). The prompt asks for a friendly colleague's tone, never "passages", and up to 3 `follow_ups`, cleaned by the hub. "Not found" is kind and suggests questions. A reworded copy of the direct answer at the start of the details is dropped.
- Panel (`AskPanel.tsx`): passage marks ([2], [2, 3], [2][8]) become page labels that open the page, punctuation before them; quotes fold under "Where this comes from"; follow-ups are buttons under the latest answer; a greeting by name when the panel is empty.
- Live check on the BoB tender through Sarvam: "how much is emd?" → "The EMD is Rs 1 Crore", then MSE exemption, proof and payment modes, with 3 follow-ups; a question the documents do not answer gets a kind reply and suggestions.
- Checks: hub 126 passed, web 30/30 with typecheck, consistency 1911/1911, repository rules 0 failures, negative examples 14/14; browser check in example-data mode.

## 2026-12-07: the product is named ClearBid; one card per requirement; manager meeting document

- Name: the portal title, top-bar wordmark and logo letter, sign-in screen, emailed and SMS code texts, and the API docs title now say ClearBid (`index.html`, `App.tsx`, `Login.tsx`, `mailer.py`, `sms.py`, `main.py`, `README.md`). Code, contracts and database keep the internal name `tip`.
- Requirements list (`RequirementList.tsx`, `styles.css`): each requirement is a rounded card: strength, "may reject the bid", category and source tags on top, the text, then document and page and a status pill. A coloured edge marks mandatory (ember) and may-reject (red) items. The review filter is now labelled "Checked by a person: All / Not yet / Checked", with a hover note; it filters whether a person has approved, corrected or rejected the item.
- Meeting document for the manager (built, not built and why, what we need, things to confirm) written as a Claude doc, outside this folder.
- Checks: hub 125 passed, web 30/30 with typecheck, consistency 1911/1911, repository rules 0 failures; browser check of the cards in example-data mode.

## 2026-12-04 (night): codes by email, password reset, Google sign-up stored in our database (D-019, contract 1.16.0)

- Request: Google sign-in and sign-up, proper email sign-in, the one-time code by email if possible, accounts stored in the database; asked whether Firebase is needed. It is not: every account is already a row in `app_user` (PostgreSQL, RLS), and Google sign-in (D-017) needs only an OAuth client. Decision record `docs/decisions/D-019-email-codes-and-password-reset.md`.
- Hub: `TIP_OTP_CHANNEL` (sms, the default, or email) and `TIP_EMAIL_PROVIDER` (console, smtp, fixed) with `TIP_SMTP_*`; new `tip_api/mailer.py` (STARTTLS or TLS, masked addresses, code never logged, a clear message when the mail server refuses the login). `routers/auth.py`: challenges carry a channel; email sign-up needs no phone and verifies the address; email sign-in sends a code when the address is verified or two-step is required; Google with email codes needs no code and marks the address verified; `POST /auth/password/forgot` (same answer for unknown addresses, 3 an hour) and `POST /auth/password/reset` (ends every session); `POST /account/email/verify`. Resending a code with the fixed provider now keeps the fixed code (before, it made a random one nobody could see). `/users/me` and the people list show two-step by the active channel. Startup refuses a wrong channel, provider or missing SMTP host. Migration 0014 (`app_user.email_verified_at`; `otp_challenge.channel`, `email`, purpose `reset`). `deploy/compose.yaml` and `deploy/.env.example` carry the new settings.
- Portal: sign-up hides the mobile field with email codes; "Forgot password?" opens an email form, then a code and new-password form; the code screen says where the code went; two-step setup with email codes is one button.
- Contract 1.16.0 (`contracts/VERSIONING.md` also gains the missing 1.15.0 and 1.15.1 lines).
- Checks: hub 125 passed (6 new in `tests/test_email_codes.py`, including a Google sign-up end to end with a stand-in token answer), web 30/30 with typecheck, consistency 1911/1911, repository rules 0 failures, negative examples 14/14; browser check of forgot password, reset and sign-up in example-data mode. API rebuilt; migration 0014 applied; the live server still uses SMS codes with the fixed code until the owner sets the email settings.
- Left: a real Gmail app password or mail service, and a Google OAuth client, both typed into `deploy/.env` by the owner.

## 2026-12-04 (late evening): one tab pill, a working AI check button, direct answers first (contract 1.15.1)

- **Tabs:** "More" now sits inside the same pill as the tender tabs, after a thin divider (`has-more` on `BubbleNav`). A "Show more" list button shared the `.more-btn` class and pushed it down; it is reset inside the pill.
- **AI check:** "Run the AI check" only switched to the Steps tab. It now starts the model pass on every read document that has not had one. The trust report counted a document as AI-checked only if the model had found items in it, so a pre-bid reply (answers, not requirements) stayed "2 of 3" forever. It now counts a finished `extract_requirements` job, shows "running" with no button while one is live, and counts against read documents. "Read again" now also re-reads files with unread pages, or unread corrigenda and pre-bid replies, when no file failed outright.
- **Ask AI:** the model returns `short_answer`, one sentence answering exactly what was asked, then the details. If it is missing, the first sentence is used ("Rs." and "No." do not end a sentence). Detail lines that only repeat it are dropped. Shown in bold above the details. Checked live with Sarvam on the DPDP tender: "Yes, MSEs are exempted from EMD submission [2][6]." then four supporting points.
- **Race fixed (found by the journeys):** a background refresh that began before "Archive tender" finished after it and put the un-archived tender back on screen. Loads and actions now take increasing numbers in `Workspace`; a load is shown only if nothing newer is on screen, so overlapping polls still update.
- **Worker stopped on one hub error:** deleting a test tender while its job reported back deadlocked in PostgreSQL. The hub answered 500 and the worker exited. Now a deadlock or serialisation failure is a retryable 503 with `Retry-After`. The worker retries a result 4 times (results are idempotent), treats 404 (job deleted) like a lost lease, and keeps looping after any 5xx. Tests: hub `test_a_database_deadlock_is_a_retryable_503_not_an_internal_error`, intelligence `test_a_result_is_retried_when_the_hub_is_busy_and_dropped_when_the_job_is_gone`.
- **Checks:** hub 119/119 (3 new tests), intelligence 101 plus 1 skipped, web 30/30 with typecheck, consistency 1909/1909, repository rules 0 failures, negative examples 14/14, browser journeys 3 passed and 2 skipped, twice in a row. Test tenders deleted afterwards.

## 2026-12-04 (evening): browser journeys on the D-018 screens

- **Result:** 3 passed, 2 skipped (the Bank of Baroda tender is not loaded on this machine), with a 5-minute cap per test (`npx playwright test --timeout=300000`).
- **Test logins:** the factory reset had removed them. Recreated "E2E reviewer" (`TIP_DEV_EMAIL`) and a read-only "E2E viewer" (`TIP_DEV_VIEWER_*`, in `deploy/.env` only), both with a verified test phone for the fixed one-time code.
- **Fixes:**
  - `e2e/ui.ts`: sign-in read the on-screen code with `textContent()` even when the note was absent, which waited until the 15-minute timeout. It now reads it only when present. `openView` waits for the tender's tab row before deciding between a tab and the More menu.
  - Main menu (`BubbleNav` in `nav` mode): items are now real links (`<a href>`), so screen readers announce links and Cmd/Ctrl-click opens a new tab. Plain clicks still switch pages without a reload.
- **Clean-up:** the four test tenders were removed with `DELETE /tenders/{id}` (four `tender.delete` audit events kept). Only the retired test certificate remains. The two test logins stay for the next run.

## 2026-12-04 (afternoon): a simpler bid desk, search, Ask AI, trust report, tender delete, company folders (D-018, contract 1.15.0)

- **Asked for:** easier screens on every tender tab and the administration page, an AI chat on the tender's documents, deleting a tender, uploading a whole folder of company evidence sorted by kind, search everywhere, and an honest answer to "is it 100% believable?". Research on other platforms' post-upload order is in D-018.
- **Fixed first (found while checking the user's Bank of Baroda tender):**
  - Document types were taken from the first matching rule, so the RFP was filed as pre-bid replies. `intelligence/docintel/fastlane.py` now scores the title zone, pages 1 to 2 and the file name. Live rows were corrected with audit events.
  - Leases were lost while the laptop slept, so the pre-bid replies were never read. The worker keeps the Mac awake while it runs (`caffeinate`, `TIP_STAY_AWAKE=0` turns it off) and the hub lets the lease owner take an expired, unswept lease back (`routers/worker.py`).
- **Hub:** migration 0013 (`delete_tender`, `tender_chat`, `tender_library_link`, library category columns); `tip_api/routers/desk.py`, `tip_api/assistant.py`, `tip_api/sorting.py`; folder upload in `routers/compliance.py`; tender documents indexed for search; permission `tender.delete`.
- **Portal:** `components/ui.tsx` (switch, segmented control, chips, search box, drawer, confirm dialog); `TrustCard`, `AskPanel`, `DocSearch`, `FolderUpload`, `TenderLibraryPanel`, `CommandPalette`; workspace tabs in pipeline order with Ask AI, Search in documents and Delete tender; Steps view with 7 steps; requirement filters as chips; compliance as filterable cards; Administration and Company rebuilt; checklist, conflicts and tasks use segmented controls. Drawers and dialogs render in a portal so they sit above the top bar.
- **Checks:** hub 116 passed; intelligence 100 passed, 1 skipped; web 30/30, typecheck and production build clean; consistency 1909/1909; repository rules 0 failures; negative examples 14/14. Browser check in example-data mode (overview trust card, evidence tab, Ask AI drawer, search palette, administration, company). Browser journeys (Playwright) not run: its browser is not installed here.
- **Left:** read the pre-bid replies of the live tender again ("Read again" on the Steps or Overview tab); run the AI check; review the 1,575 items. See KI-52 to KI-54.

## 2026-12-04: fast lane, AI provider, sign-up and two-step sign-in (D-016, D-017, contract 1.14.0)

- **AI provider (D-016):** Administration > AI provider picks Sarvam, Groq, Gemini, any OpenAI-compatible service or the local Ollama model, with three switches (checking requirements, document summaries, compliance; compliance off by default). The key is encrypted with `TIP_SECRET_KEY`, never shown again and never audited; the worker fetches it per job. Model windows run in parallel (1 to 16 requests at once). A 402, 401, 403 or 404 from the provider stops the job with the reason; 429 and 5xx are retried.
- **Fast lane (D-016):** a `triage_document` job runs before parsing: document type by rules, GeM facts with page and quote, empty tender fields filled (title, buyer, number, dates), and one AI summary labelled as such. "Mark as" corrects a type. Live progress messages appear while a job runs.
- **Sign-in (D-017):** create an account (joins the organisation as Viewer; the first account while there is no active administrator becomes administrator), Google sign-in when OAuth credentials are set, and a 6-digit code to the mobile (`TIP_MFA_REQUIRED=1`). SMS through Twilio or Fast2SMS; development mode shows the code on screen.
- **Web:** Steps tab (5 steps) is the tender's first page; "Start from documents" on the tender list; sign-in, sign-up and two-step screens; AI provider panel.
- **Database:** migration 0012 (ai_setting, document_summary, otp_challenge; new columns on document, tender, app_user, user_session).
- **Incident:** writing the fast-lane module first overwrote `intelligence/docintel/triage.py` (page triage, used by the parser). It was restored from the original zip the same day and the new module renamed `fastlane.py`; all intelligence tests pass.
- **Checks (4 Dec):** hub 95, intelligence 96 plus 1 skipped, web 30 with typecheck and production build, consistency 1894, repository rules 0 failures, negative examples 14. Browser check on the live stack: sign-in, mobile enrolment with a code, sign-in code, upload of two synthetic PDFs (sorted and summarised by Sarvam in 1.3 to 2.1 s, tender fields filled), full reading (first Docling run 108 s while models load, then 3 s), AI check of the RFP through Sarvam in 2.3 s, AI provider test 329 ms. No key appears in any log.
- **Later the same day:** Fast2SMS route is a setting (`TIP_FAST2SMS_ROUTE`: `q` Quick SMS without DLT, the default; `otp`; `dlt` with sender and template), and Fast2SMS's refusal reason is shown on screen. Hub 99 tests.
- **Fixed sign-in code (D-017 addendum):** `TIP_SMS_PROVIDER=fixed` with `TIP_OTP_FIXED_CODE`; never sent or shown; the code box takes 4 to 8 digits. Used on this laptop because Fast2SMS needs a ₹100 recharge first (KI-51). Hub 100 tests, web 30.
- **Not done:** Google sign-in not tried (no OAuth credentials); real SMS not tried; fast lane not tried on real tenders (KI-49).
- **Interface redesign (same day, user asked for motion, bubble menus and one step at a time):**
  - colours from the user's palette (cream, stone, charcoal, ember); ember is only for actions, and meanings keep their own colours (green met, ochre review, red stop, blue fixed); light by default, dark follows the system;
  - fonts bundled for offline use: Inter for text, Bricolage Grotesque for headings;
  - `BubbleNav`: the main menu, the tender views and the sign-in switch are bubbles that slide to the chosen item; less-used views sit under "More"; arrow keys move between tabs; the account is behind an avatar menu;
  - the tender Steps tab is a wizard: one step on screen, a progress rail, Back and Next, a nudge when a later step is ready;
  - less on screen at once: AI summary shows 2 lines with "Read more", 4 facts with "+N more", "Check with AI" folded, "Or create with a title" folded;
  - motion in CSS only (rise, pop, page change, count-up numbers, deadline countdown); all of it is switched off when the system asks for reduced motion;
  - Playwright journeys moved to shared helpers (`e2e/ui.ts`) for the new menus and the fixed sign-in code.
  - **Checks:** web typecheck (app and e2e) clean, web 30, production build, consistency 1904, repository rules 0 failures; browser check of home, wizard, More menu, Requirements, sign-in and code step in light, dark and at phone width. Playwright journeys not run: its browser is not installed on this laptop.

## 2026-11-30 to 2026-12-03: remaining phases P4-04, P6a, P5, P6b, P7, P8

- **Machine:** the project folder had been removed from `D:`. The repository was cloned again from GitHub; `deploy/.env` was rebuilt from the running containers' settings (database passwords) and new values (worker token, e2e logins) written straight into it, nothing printed. Python and web dependencies reinstalled.
- **P4-04 (D-010, contract 1.9.0):** document versions supersede older ones' items, with a listed difference; corrigendum amendments linked to the items they touch, acknowledged by a person, date changes applied on request (audited). Speed fixes KI-11, KI-12, KI-28 (contents windows), KI-32.
- **P6a (D-011, 1.10.0):** tender lifecycle with guards and history; company evidence records; eligibility by fixed rules (met, not met, no data, needs a person); go/no-go brief and Manager's decision with snapshot.
- **P5 (D-012, 1.11.0):** evidence library with full-text search; `map_compliance` worker job (numbers by code, model judge with verified quote); compliance review and OEM sign-off; QCBS scoring (RFP p.35 example exact); XLSX, DOCX and JSON exports with banned-phrase warnings.
- **P6b (D-013, 1.12.0):** tasks (bulk assign, Document 07 state machine, My tasks), user administration, every 403 audited, role matrix tested (19 permissions × 9 roles), closed tenders read-only, retention deletion with two people.
- **P7 (D-014, 1.13.0):** feedback triage into a regression set; intelligence packs attached to every job, activated only after a passing gate, rolled back in one call.
- **P8 (D-015, 1.13.1):** login rate limit, security headers, TLS proxy profile, non-superuser migration role (applied to the live database after a backup in `backups/`), backup and restore (tested on the live data in a second stack: identical counts, audit chain intact, upgraded 0009 to 0011), clean install script (tested), offline Docling test, three new browser journeys, security self-review, UAT protocol.
- **Checks (3 Dec):** hub 88, intelligence 86 plus offline test, web 30 with typecheck and build, browser journeys 5, consistency 1865, repository rules 0 failures, negative examples 13.
- **Not done (needs people or data):** E-04 labels, a real corrigendum, real datasheets and company documents, the usability study and UAT, TLS on the office network.

## 2026-11-29: OCR for pages without a text layer (D-009)

- **Why:** the user uploaded a GeM bid saved through "Print To PDF"; it had no text, so nothing was read.
- **Change:**
  - pages with no text layer are parsed by Docling with RapidOCR (full page), so tables survive;
  - quotes on those pages are checked against the recognised text and marked at most `ocr_fuzzy`;
  - GeM labels and inline fields tolerate OCR junk, and a missing field on an OCR'd bid says "check the page";
  - the coverage line says which pages were read by OCR; a "Read again" button re-parses a document with unread pages;
  - the worker was restarted without `TIP_MODEL_THREADS` (user's choice).
- **Measured on that bid:** 8 of 8 pages read in 272 s (213 s OCR), 14 of 19 GeM fields, 13 rule candidates. Hindi is not read.
- **Checks run:** intelligence 70, API 48, web 26 passed; tsc clean; consistency 2,380 pass; repository rules 0 failures.
- **Switched off the same day:** the stakeholder confirmed OCR is not needed now, and it lengthens processing. OCR is off unless the worker has `TIP_OCR=1`; the code and tests stay. The "Read again" button was removed; the coverage line says OCR is switched off.

## 2026-11-29: processing time in the portal (D-008, contract 1.8.0)

- **Asked for:** upload a new RFP in the portal and measure how long it takes.
- **Change:** migration `0006` adds `job.started_at` and `job.finished_at` (earlier jobs filled from their run manifests: 44 of 44). `processing-status` gains optional `job_type`, `document_version_ids`, `created_at`, `started_at`, `finished_at`. The documents list shows "Read" and "Model check" times under each document, counting up live while a job runs, with the wait for the worker shown apart.
- **Checks run:** API 48, intelligence 64, web 25 passed; tsc clean; consistency 2,380 pass; contract negatives 12 rejected; repository rules 0 failures; Playwright dashboard passed with a new timings step.

## 2026-11-26: P4-03 requirement context, buyer terms, bid checklist (D-007, contract 1.7.0)

- **Asked for:** "build next phase". The day before, the user had said the requirement list looked like every paragraph.
- **Read first:** 37 random stored items. About half were real bidder requirements; the rest were bare list items, buyer terms or the running header.
- **Requirement context:**
  - `docintel/context.py` finds:
    - running headers and footers (a line on five or more pages);
    - lead-ins (the sentence ending with ":" before a list or a table, in the same section);
    - the buyer's own terms.
  - **Rules (`obligations` 0.3.0):**
    - a list item under an obligation lead-in is a requirement, with text = lead-in + item and two verified sources;
    - running lines are skipped;
    - an introduction is not listed on its own;
    - buyer terms are "informational".
  - **Model pass (`model_pass` 0.2.0):**
    - headings, running lines and introductions shown alone are dropped;
    - lead-ins are attached;
    - the model's "mandatory" is never used on its own.
  - **Answer cache** (opt-in, `TIP_ANSWER_CACHE`), keyed by model, instructions and window.
- **Checklist (`checklist` 0.1.0, FR-31, FR-32):**
  - Sources: the submission table under its lead-in, the eligibility table's proof column, and EMD and ePBG from the GeM bid.
  - Garbled bullets are checked part by part; text is never joined.
  - Hub:
    - migration `0005` adds table `checklist_item` (RLS);
    - `GET /tenders/{id}/checklist` and `POST /checklist-items/{id}`, audited, with the new permission `checklist.update`;
    - a newer run supersedes, and status, owner and note carry over by name.
  - Web:
    - a Checklist tab (progress, one-click done, owner, "listed twice", "Show in document");
    - the overview card;
    - the requirement list hides buyer terms and unconfirmed model suggestions behind "Show them".
- **Result on the BoB RFP** (replay of the 20 Nov model answers; `experiments/reports/P4-03.md`):
  - model-only items 750 → 284;
  - model-only "mandatory" 722 → 10;
  - "rules and model" 906 → 1,313;
  - 629 items carry their lead-in;
  - 305 items hidden by default;
  - checklist: 18 of 18 Annexure 01 documents, 12 eligibility proofs, EMD and ePBG.
  - In a 40-item read (mine, not labels), about 25 of the 28 shown by default are real bidder requirements.
- **Live:**
  - The model job was re-run for the RFP and the GeM bid with the cache seeded. The RFP took about a minute instead of 40.
  - The tender holds 1,847 requirements, 32 checklist items, and the same 2 open conflicts.
- **Checks run:**
  - intelligence 64, API 48 and web 21 passed; tsc clean;
  - consistency 2,367 pass; contract negatives 12 rejected (2 new); repository rules 0 failures;
  - web build OK;
  - Playwright: M1 journey passed (3.2 min); the dashboard journey passed, including the new checklist step (18 Annexure 01 documents, Integrity pact opens p. 73 boxed).
- **Left:**
  - KI-37 to KI-41;
  - P4-04 corrigenda (needs a real corrigendum and your precedence decision);
  - E-04 labels.

## 2026-11-25: P4-02 conflicts between documents, dashboard, archived tenders (D-006, contract 1.6.0)

- **Asked for:** start P4-02, and a proper dashboard for the stakeholder meeting on 26 Nov, without the browser-test tenders.
- **Framework:** stayed on React with the existing design system. The app was already React; switching to Tailwind the day before a meeting would have added risk and no function.
- **Conflicts:**
  - `docintel/reconcile.py`: deterministic, no model. It compares 9 GeM bid fields with every statement of the same fact in the other documents. Each statement is quote-verified against the PDF; amounts are read in crore and lakh, dates in words or digits.
  - The worker job `reconcile_requirements`.
  - The hub queues the check after the last parse of a tender with two or more documents, if the worker can run it.
  - A newer check supersedes open conflicts; resolved ones keep their decision.
  - `POST /conflicts/{id}/resolve`, audited.
- **Dashboard (D-006):**
  - `GET /dashboard` gives per-tender counts.
  - The home page is a portfolio: four numbers (live tenders, still to review, open conflicts, next closing date) and a table with closing date, documents, requirements, review progress and conflicts.
  - The tender page has three tabs:
    - **Overview:** key facts from the GeM bid, each clickable to its page; conflicts; counts; requirements by category, with bars that open the filtered list; rejection risks; documents to attach.
    - **Documents and requirements:** the existing view.
    - **Conflicts:** both sources with "Show in document", resolution, and what was compared.
- **Archive:**
  - `archived_at` on tenders and `POST /tenders/{id}/archive`; lists hide archived tenders.
  - The 15 test and acceptance tenders were archived (reversible).
  - The M1 browser test now archives its own tender.
- **Tender dates from the GeM bid:**
  - Empty closing and opening dates fill from `gem.bid_end` and `gem.bid_opening`.
  - The real tender was filled once by a direct SQL update (KI-36).
- **KI-27 fixed:** "may reject the bid" only where the text says so (343 down to 22 on the RFP). Stored items were corrected once with the same rule (330 rows).
- **Result on the BoB tender:**
  - 2 critical conflicts: MSE and startup relaxation, GeM bid "No" against RFP p. 77 "MSE / Start-ups - Rs. 7.50 Crores".
  - 5 facts agree: turnover ₹12 crore, experience 3 years, EMD ₹1 crore, closing and opening times.
  - 2 facts are not stated in the RFP: validity and ePBG.
  - **This is the M2 conflict test.**
- **Checks run:**
  - intelligence 55 passed; API 46 passed; web 18 passed; tsc clean; build OK;
  - Playwright: M1 journey passed (3.0 min); new dashboard journey passed (portfolio, overview, conflict with both sources, source page boxed, category filter);
  - consistency 2,351 pass; repository rules 0 failures; contract negatives 10 rejected.
- **Demo script:** `docs/DEMO_26_NOV_2026.md`.
- **Left:** KI-33 to KI-36; P4-03 checklist and corrigenda; E-04 labels.

## 2026-11-18 to 2026-11-25: P4-01 local model pass (D-005, contract 1.5.0)

- **Contract 1.5.0 (D-005):**
  - `GET /worker/document-versions/{id}/canonical`: lease-bound read of a stored parse (closes KI-16);
  - optional `found_by` on requirements (`rules`, `model`, `gem_fields`);
  - migration 0003; a valid and an invalid example.
- **Model pass:**
  - `aiengine/windows.py`: numbered text units (paragraphs, list items, headings, table rows) in reading order, in section-aware windows of about 6,000 characters. Question-and-answer tables are skipped.
  - `aiengine/extract.py`:
    - Gemma 4 E4B via Ollama; the model must cite the unit it quotes;
    - every quote is checked against the unit and the PDF page, and threshold numbers against the quote;
    - modality comes from the words first; confidence is computed;
    - cut-off answers are asked again in halves (KI-31);
    - results are merged with the rule items.
  - Worker `extract_requirements`: a checkpoint after every window, so restarts resume. `TIP_MODEL_THREADS` caps the model's CPU threads.
- **Rules fix (KI-30):** sentences were cut after "Rs." and "No."; found by the new tests.
- **Workspace:**
  - "Check with the model" on each parsed document, with progress;
  - a "Found by" label and filter;
  - threshold, proof to attach and "bid may be rejected" under the selected item.
- **Run on the BoB tender** (`experiments/reports/P4-01.md`, run 2 after the KI-31 fix):
  - RFP: 102 windows, 0 lost, 1,592 model items accepted and 95 quotes dropped as not in the source;
  - 901 of 1,097 rule items confirmed, 744 model-only, 1,841 after merge;
  - GeM bid: 6 model-only items;
  - pre-bid file: none, by design.
  - **No accuracy is claimed:** E-04 needs your labels.
- **Setup notes:**
  - `gpu-worker` is now registered for `extract_requirements`; only its capability list was changed, not its token.
  - The viewer dev account was updated to the new login in `deploy/.env` (25 Nov 2026; nothing printed).
- **Checks run:**
  - intelligence 49 passed; API 43 passed; web 15 passed; tsc clean; build OK;
  - Playwright M1 journey passed (3.5 min);
  - consistency 2,343 pass; repository rules 0 failures; contract negatives 9 rejected.
- **Left:** E-04 (labels); KI-27, KI-28 and KI-32; P4-02 conflicts.

## 2026-11-17: P4-00 document outline, rule-based requirement candidates, workspace redesign

**Asked for:** upload a document and have it split into sections with its requirements extracted, plus a less generic-looking interface.

- **Outline (`docintel/sections.py`, `cdr.py`):** heading levels come from numbering (1, 1.1, Annexure, Section N), because Docling marks every heading as one level. `GET /document-versions/{id}/outline` (contract 1.4.0, D-004). RFP: 397 headings over 5 levels, 30 top-level entries.
- **Requirement candidates (`docintel/obligations.py`):** obligation sentences (shall, must, should and so on) and numbered compliance-table rows, from every document of a tender, inside the parse job. Every quote is checked against the page text layer, or the cell's own box; unverified items are dropped and counted. Question-and-answer tables (pre-bid queries, the RFP's blank query form) are skipped. Category is taken from the deepest heading first. All items start as "needs review".
- **Result on the BoB tender after re-reading:** 1,135 candidates (RFP 1,098, GeM bid 36, 1 GeM field not stated). Categories: technical 490, scope 191, legal 153, commercial 119, other 59, submission 44, eligibility 37, EMD 18, scoring 12, bid details 12. Modality: mandatory 933, preferred 88, not stated 100. The pre-bid file yields none (all question-and-answer tables). **Accuracy is not measured:** no labels yet (E-04).
- **Web redesign:** three columns (documents and contents, the page, requirements). Requirements are grouped by document, then section, with filters, and the review panel opens under the selected item. Plain top bar, light and dark themes, one green action colour. New `DocumentViewer` (any page, zoom, highlight) replaces `EvidenceViewer`; fixed an overlapping-render bug that drew pages mirrored. Outline hides parser noise ("OR", blanks).
- **Checks run:** intelligence 40 passed; API 42 passed; web 14 passed, tsc clean, build ok; Playwright M1 journey passed (2.3 min, real worker; selectors updated for the new markup); consistency 2325 checks pass; repository rules 0 failures; contract negatives 8 rejected. Browser check at 1440 px light, 800 px dark and 375 px phone (no sideways scroll); outline click goes to its page; selecting a requirement shows its box.
- **Left:** the highlight covers the whole paragraph, not the sentence (like KI-15); KI-23 to KI-26; P4-01 model pass and E-04 need your RFP labels.

## 2026-11-17: P3-05 and P3-06; P3 implementation complete

- **P3-05 browser test:**
  - added Playwright 1.49.1 (pinned), `apps/web/playwright.config.ts`, `apps/web/e2e/m1.spec.ts`, and `apps/web/e2e/pdf.ts` (a synthetic GeM-like PDF built at test time);
  - the journey: sign in; create a tender; **click the real upload button**; wait for the worker; open a field with its highlight; correct it; reload; check both values and the history; a viewer sees no review buttons and no upload control;
  - passed 3 times on the real GPU worker and once on the mock worker;
  - Vitest now ignores `e2e/`;
  - CI job `e2e` added, using the mock worker and throwaway accounts. It has not run in CI (no git host).
- **Bug found and fixed:** the first browser run failed because the worker's work folder had vanished after start-up (`FileNotFoundError`, cause outside the worker). The folder is now re-created per job, with a regression test (KI-22).
- **Mistake made and fixed:** a `sed` edit turned `\d+` into `d+` in the test, failing the mock run; corrected and re-run.
- **P3-06 contract freeze** (decision D-003):
  - all 16 findings decided;
  - format checks enforced in the tools (they refuse to run without `rfc3339-validator`), with two new invalid examples (bad UUID, bad date-time);
  - flag vocabulary, `attempt` meaning and illustrative examples registered;
  - Document 06 v0.2 gains the 401, 404 and 428 codes and the foreign-key/RLS rule;
  - `GET /audit/verify` is in the contract;
  - **contract v1 frozen at 1.3.0**. No JSON Schema changed.
- **M1 record:** `docs/M1_SIGNOFF.md`. M1 is demonstrated end to end; open are the GEM-BOB labels and git.
- **Final checks:** API 41, intelligence 30, web 11 plus typecheck and build, M1 browser journey, consistency 2317/2317, repository rules 0, negative contract examples 8/8.

## 2026-11-15: P3-04 review screen (complete)

- **Added:**
  - review calls in `apps/web/src/api/client.ts` and the mock;
  - `apps/web/src/components/ReviewPanel.tsx` (approve, correct, reject, history, stale-edit handling, read-only for viewers);
  - status badges, "X of N reviewed" progress and a "Needs review only" filter in `pages/Workspace.tsx`;
  - styles;
  - `ReviewPanel.test.tsx` (6 tests);
  - a local test viewer account (password generated into the git-ignored `deploy/.env`).
- **Behaviour:**
  - the machine value and its quote are always shown, with "Corrected to …" beside them;
  - number fields accept Indian digit grouping ("1,00,00,000") and refuse words;
  - a correction or rejection needs a reason;
  - a 409 shows "Someone changed this item since you opened it", then reloads;
  - after a re-parse the selection follows the item with the same attribute.
- **M1 browser run** on tender `ca2a6d54-…`, GEM-BOB parsed by the real worker (`experiments/results/P3-04/20261115T171824Z/m1_evidence.json`):
  - 1 passed: corrected the EMD amount (value as stated, reason Other, comment "M1 demo test"), reloaded, saw both values, the highlight on p. 2 and the history.
  - 2 passed: reject without a reason was blocked on screen.
  - 3 passed: approve in tab 2, then reject from stale tab 1 got the 409 message and reloaded; no reject in history.
  - 4 passed: the viewer saw state and history, no buttons, no upload control.
  - 5 passed: the screen count matched the API (1 of 18).
  - 6 passed: API 41, intelligence 29, web 11 plus typecheck and build, consistency 2306/2306, repository rules 0, contract examples 6/6.
- **Not covered:** the upload button itself was not clicked; the built-in browser cannot pick files, so the same API call was used (KI-20).
- **M1 status:** the journey works end to end. Still open for M1 sign-off: your GEM-BOB labels (P3-02 criterion 2) and an automated browser test (P3-05).
- **Next:** P3-05 (`NEXT_TASK.md`).

## 2026-11-15: P3-03 review service (complete)

- **Contract 1.2.0** (decision D-002): `POST /reviews` takes a review request; the server sets reviewer, organisation, run and time; `If-Match` required (428 if missing, 409 if stale); new `GET /tenders/{tender_id}/reviews` and `GET /requirements/{id}/history`; new code `E_PRECONDITION_REQUIRED`. No JSON Schema changed.
- **Added:**
  - migration `0002_review_feedback.py`: `reviewed_by` and `reviewed_at` on requirement, a review-status check, and an append-only `feedback` table with RLS;
  - `apps/api/tip_api/routers/review.py` (review, state, history, carry-over);
  - the carry-over call in `routers/worker.py`;
  - `apps/api/tests/test_reviews.py` (14 tests);
  - `experiments/p3_03_acceptance.py`.
- **Rules:**
  - a review never changes `text`, `normalized` or `sources`;
  - a correction needs `after.value` and a reason code; a rejection needs a reason; approve takes no value;
  - the audit event holds states, row versions and the feedback ID only, never the values;
  - approved and corrected decisions carry over on re-parse when attribute **and** quote match (KI-17).
- **Fixed on the way:** the review request silently ignored unknown fields such as `reviewer_id`. It never used them, but the contract forbids them; they are now refused (found by a test).
- **Acceptance on the real GEM-BOB tender** (`experiments/results/P3-03/20261115T162911Z/`):
  - 1 passed: correcting `gem.contract_period` persisted after reload; the original value and quote are unchanged; history shows "correct" by the reviewer.
  - 2 passed: all 3 feedback records are schema-valid.
  - 3 passed in tests: viewer 403, stale 409, missing 428, other organisation 404.
  - 4 passed: after a real re-parse, the 2 approvals and the correction moved to the new items; the other 15 fields returned to pending.
  - 5 passed: API 41, intelligence 29, web 5 plus typecheck, consistency 2306/2306, repository rules 0, contract examples 6/6; migration 0002 upgrades, downgrades and upgrades cleanly.
- **Note:** the correction in the dev data ("5 years 2 days") is a test action, marked in its note.
- **Next:** P3-04 (`NEXT_TASK.md`).

## 2026-11-15: P3-02 GeM metadata extraction (done except acceptance 2)

- **Added:** `intelligence/docintel/gem_fields.py` (deterministic, no LLM: label/value pairing by table position, inline block patterns, numbers and dates parsed in code, `not_stated` for absent fields); GeM extraction in the worker's parse job (`intelligence/worker/__main__.py`); a shared run ID between items and run manifest (`worker/hub_http.py`); supersede-on-re-parse in the hub (`routers/worker.py`); not-stated and review notes in the workspace (`Workspace.tsx`); tests `intelligence/tests/test_gem_fields.py` (8), 2 worker-handler tests, 1 API test; `experiments/p3_02_acceptance.py`; a blank label sheet `eval/labels/BOB-DPDP/0.2.0/gem_metadata.csv` (field names only).
- **Deviation from the plan, on purpose:** the plan said "chain an extraction job after parsing". Workers have no endpoint to read a stored CDR, so the parse job extracts GeM fields while the parse is in memory and returns them in the same result (allowed by `job-result`). Criterion 1 (no manual start) still holds. Recorded as KI-16 for P4.
- **Fixed on the way:** `confidence()` gave an unverified quote 0.043 instead of 0 (found by a new test); my own acceptance script reported criterion 2 as passed while no labels existed (a message string evaluated as true). Both fixed; criterion 2 now reads "NOT CHECKED".
- **Acceptance on the real samples** (`experiments/results/P3-02/20261115T160259Z/`):
  - 1 passed: 18 items appeared after upload with no manual job start (17 GEM-BOB fields plus estimated value `not_stated`).
  - 2 **not checked**: the label sheet has no values yet. The extractor's values are in `acceptance.json` for comparison once you label.
  - 3 passed: all 17 quotes verbatim against the PDF text layer; all 17 evidence boxes contain their label and value in the PDF (`box_check.json`, an automatic check that replaces the planned eye check of 5).
  - 4 passed: GEM-SIDBI produced no items; its coverage reports 7 pages without a text layer.
  - 5 passed: API 27, intelligence 29, web 5 plus typecheck, consistency 2300/2300, repository rules 0, contract examples 6/6.
- **Next:** P3-03 (`NEXT_TASK.md`); in parallel you fill the label sheet.

## 2026-11-10: P3-01 real parse worker (complete)

- **Contract 1.1.0** (decision D-001): `GET /worker/document-versions/{id}/content`, lease-bound; `GET /document-versions/{id}/coverage` for the UI. No JSON Schema changed.
- **Added:** `intelligence/docintel/pipeline.py`; `intelligence/worker/__main__.py`; download and run metrics in `worker/hub_http.py`; hub endpoints in `routers/worker.py` and `routers/core.py`; `apps/web/src/components/CoverageLine.tsx`; tests `intelligence/tests/test_pipeline.py`, `test_parse_worker.py`, `pdfgen.py`, and four API tests; `experiments/p3_01_acceptance.py`, `experiments/p3_01_kill_test.py`; `experiments/reports/B-01.md`.
- **Fixed on the way:**
  - finished jobs now show stage `done` (KI-09);
  - the temporary tender copy left by a killed worker is wiped when it restarts;
  - the documents card no longer overflows on narrow screens.
- **Acceptance on the real samples:**
  - 1-5 passed: 4 schema-valid CDRs stored; every page listed; RFP pp. 4, 5, 6, 70, 80 restored to recall 1.0; all 7 GEM-SIDBI pages reported `no_text_layer`; Table A 90 rows; criteria marks sum to 100. Results in `experiments/results/P3-01/20261110T123714Z/`.
  - 6 passed: `test_worker_downloads_only_documents_of_its_current_lease`.
  - 7 and 8 passed: the worker was killed at checkpoint page 76, resumed at page 76 as attempt 2, and left no temporary files. Results in `experiments/results/P3-01-kill/20261110T125518Z/`. The dead lease was expired in the database instead of waiting 5 minutes.
  - 9 passed: timings in `experiments/reports/B-01.md`.
  - 10 passed: API 26, intelligence 19, web 5 plus typecheck, consistency 2304/2304, repository rules 0, contract examples 6/6.
- **A check bug, fixed:** the first acceptance run reported the marks check as failed. The check (copied from E-01) scanned every table of the full document instead of pp. 21-26; scoped to its pages, the marks sum to 100. The parser output was correct throughout. The kill test also had a start-up race, fixed and re-run.
- **Also seen:** a job orphaned when the session crashed was re-queued and finished as attempt 2 by a new worker (FR-50 in practice).
- **Next:** P3-02 (`NEXT_TASK.md`).

## 2026-11-08: Stakeholder feedback assessment (SF-01 to SF-13)

- **Added:** `docs/STAKEHOLDER_FEEDBACK_INTEGRATION.md` (interpretation, mapping, audit, impact, roadmap, benchmarks B-01 to B-07, data model proposal, questions).
- **Revised:** P3-01 in `NEXT_TASK.md` (OCR deferred; no-text pages reported; timings recorded).
- **Status:** no code, migration, contract or requirement changed. Waiting for approval and answers to Q1 to Q10.

## 2026-11-08: Single-developer audit and continuity files

- **Context:** the project now has one implementation owner. Audited P0 to P2 against the repository.
- **Added:** `PROJECT_CONTEXT.md`, `TASK_STATUS.md`, `ARCHITECTURE_DECISIONS.md`, `IMPLEMENTATION_LOG.md`, `KNOWN_ISSUES.md`, `NEXT_TASK.md`, `docs/SINGLE_DEVELOPER_PLAN.md`. Recorded CR-15 and INT-05.
- **Found:** workers cannot download document bytes (CR-15, KI-01); there is still no git repository (KR-01).
- **Fixed earlier the same day:** the mock worker exited if it started before the API. It now retries; the API and mock worker restart automatically (`tools/mock_worker/__main__.py`, `deploy/compose.yaml`).
- **Checks:** API 22 passed (real PostgreSQL); intelligence 10 passed; web 2 passed and typecheck clean; consistency PASS; repository rules 0 failures; negative contract examples 6/6. A manual smoke test through http://localhost:5173 passed: login, create tender, upload GEM-BOB, mock worker processed it, state `analysis_ready`.
- **Next:** P3-00, then P3-01 (`NEXT_TASK.md`).

## 2026-11-03: P1 feasibility and P2 foundation

- **P1:**
  - built triage, parser adapters, the CDR normaliser, OCR wrapper, worker runtime, LLM client, validation chain and evaluation metrics;
  - ran E-01, E-02, E-03 and E-05 part 1;
  - wrote reports in `experiments/reports/`;
  - added evidence to ADR-006, 007, 009 and 010; added Document 04 section 5a.
- **P2:**
  - built the FastAPI hub (identity, RLS, tenders, documents, audit, jobs, worker API), a migration, the mock worker and Docker Compose;
  - built the React app (shell, workspace, evidence viewer);
  - extended CI with api, intelligence and web jobs, though CI has never run.
- **Bug found by a test:** the number check accepted 2000 against "200 CC". Fixed with value comparison.
- **Status and details:** `docs/PHASE_STATUS.md`, `docs/P2_FOUNDATION.md`.

## 2026-11-02 and 2026-11-03: P0 baseline

- Produced documents 01 to 10, the RTM, ADRs, contracts, work packages, registers and the `docs/` baseline. Measured hardware on one machine. Page-triaged the samples. Wrote the decision checklist and the repository standards.
