# NEXT TASK

Updated 4 Dec 2026, afternoon. **Added:** a simpler bid desk with pipeline tabs, a trust card, search in documents and everywhere (Ctrl or Cmd + K), Ask AI with checked quotes, tender delete, company folder upload sorted by kind (D-018, contract 1.15.0). To finish:

- On the live Bank of Baroda tender, press **Read again** for the pre-bid replies (they were never read; the laptop slept), then run the **AI double-check** on each document.
- Review mandatory and "may reject the bid" items first (Requirements tab, chips at the top).
- Install the Playwright browser (`npx playwright install chromium`) and run the browser journeys.

Updated 4 Dec 2026. **Added 4 Dec:** fast lane, AI provider in the portal, sign-up, Google sign-in and mobile two-step (D-016, D-017, contract 1.14.0). To finish them:

- Delete `API Key.md` from the project folder (the key is now stored encrypted) and consider rotating the Sarvam key, since it sat in a plain file.
- In the Sarvam dashboard, turn off training and retention on your data.
- Real SMS: set `TIP_SMS_PROVIDER=twilio` or `fast2sms` with its credentials in `deploy/.env`, and `TIP_SMS_DEV_ECHO=0`.
- Google sign-in: create an OAuth client in Google Cloud Console with redirect URI `<TIP_PUBLIC_URL>/api/v1/auth/google/callback`, then set `TIP_GOOGLE_CLIENT_ID` and `TIP_GOOGLE_CLIENT_SECRET`.
- Run the fast lane on real GeM bids and RFPs (KI-49).

Earlier, 3 Dec 2026. **Every planned phase is built and tested:**

| Phase | Decision | Contract |
|---|---|---|
| P4-04 Versions and corrigenda | D-010 | 1.9.0 |
| P6a Decision workflow | D-011 | 1.10.0 |
| P5 Compliance | D-012 | 1.11.0 |
| P6b Team workflow | D-013 | 1.12.0 |
| P7 Improvement | D-014 | 1.13.0 |
| P8 Hardening | D-015 | 1.13.1 |

Evidence: `TASK_STATUS.md` and `IMPLEMENTATION_LOG.md`. How to run and maintain it: `docs/OPERATIONS.md`.

**Nothing from these phases is committed yet.**

## What is left needs people or real documents (no more code is planned)

1. **Commit and push** the work since `6a58690`. Mark the shell scripts executable when adding them: `git add --chmod=+x deploy/install.sh deploy/scripts/*.sh deploy/db-init/02-harden.sh`.
2. **RFP labels for E-04** (about 2 days, you): RFP pp. 21-33 and 76-80 with `eval/templates/requirement_labels.template.csv`, reading the PDF yourself. This gives the accuracy number M2 needs.
3. **Real documents** (KI-42):
   - a corrigendum, to check D-010's reader;
   - product datasheets and company documents (O-05), to check compliance mapping and eligibility (M3).
4. **Table A at 90 rows** (KI-25, now 88): needs a look at the 2 rows that fail their quote check on the real RFP.
5. **The usability study (E-10) and UAT (Gate 7):** run `docs/UAT_AND_USABILITY_PROTOCOL.md` with the bid desk, pre-sales and a manager.
6. **Office use over HTTPS:** try the `lan` profile on the office network (`docs/OPERATIONS.md` section 4).
7. **Re-measure the model pass** after the KI-28 and KI-32 fixes, on the BoB RFP (about 45 minutes of GPU time).

## Security findings to schedule

S-1 to S-7 in `docs/SECURITY_REVIEW_P8.md`. None blocks a pilot on one office machine.
