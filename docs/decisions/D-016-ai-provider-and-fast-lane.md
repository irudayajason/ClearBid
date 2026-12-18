# D-016 AI provider choice and the upload fast lane

| Field | Value |
|---|---|
| Date | 4 Dec 2026 |
| Status | Accepted for the prototype (built and tested with test doubles). O-08, which asks whether a paid cloud model is allowed for real tenders, is still the stakeholder's to answer. This record makes the cloud option available; it does not answer O-08. |
| Contract | 1.14.0 (minor). Changes: new schema `document-summary`; optional `document_summary` in `job-result`; job type `triage_document`; endpoints `GET`/`PUT /ai-settings`, `POST /ai-settings/test`, `GET /worker/ai-config`, `GET /tenders/{id}/document-summaries` and `POST /document-versions/{id}/type`; `doc_type` `auto` on upload; `title_auto` on `POST /tenders` |
| Requirements | FR-04 (GeM fields), SF-08 (remote AI optional), NFR on time-to-first-result |

## Problem

The local model is the only AI path. On a laptop without a GPU, a 200-page RFP takes about 45 minutes and the CPU runs at 100 %. The stakeholder wants something like Tendrio: documents are sorted and summarised while they upload, and each step of the work is shown in order.

## Decision

1. **The organisation chooses where the model runs.** An administrator or AI steward makes the choice under Administration > AI provider. There is a new permission, `ai.configure`. The choices are:
   - the local Ollama model, which is the default;
   - Sarvam (`sarvam-105b`);
   - Groq;
   - Gemini;
   - any other OpenAI-compatible `/chat/completions` service.
2. **The key is write-only.**
   - It is encrypted with Fernet. The encryption key is `TIP_SECRET_KEY`, or a `.secret_key` file the hub creates in its storage folder.
   - It is never returned to a browser. The portal only shows that a key is set and its last four characters.
   - It is not written to the audit trail.
   - Only a worker's bearer token can read it, through `GET /worker/ai-config`.
   - A remote address must use https.
3. **AI is used in three places only, each with its own switch:**
   - the requirement check (the existing model pass);
   - the per-document summary, which is new;
   - the compliance judge. This one is off by default for remote providers, because it sends passages from our own company documents.

   Parsing (Docling), the rules, GeM fields, dates, the checklist, conflicts and eligibility stay as code.
4. **Remote calls run in parallel.** The API adapter declares `parallel` (1 to 16). The model pass then asks that many windows at once. The checkpoint is keyed by window, so the order of answers does not matter. The local model stays at 1.

   A provider error that no retry fixes fails the job with a plain reason:
   - no credit left (402);
   - key refused (401 or 403);
   - unknown model (404).

   Rate limits (429) and server errors are retried with back-off. Sarvam is called with reasoning off.
5. **Upload fast lane: the `triage_document` job.** It is queued before the full parse and leased first. It reads only the first 8 pages' text layer, so it takes seconds. It returns:
   - **the type**, from fixed rules on the title pages and then the file name. The model's guess is used only when no rule fits, and is shown as "suggested by AI".
   - **facts read by code**: bid number, buyer, bid end and opening times, item category, EMD, value and quantity. Each fact keeps its page and the exact line it came from.
   - **one AI summary** (2 or 3 sentences and up to 5 points). It is labelled as AI and is never used for a count or a decision.
6. **The hub fills only empty tender fields** from these facts, and audits each fill as `tender.autofill`.
   - The title is replaced only if the tender was created with `title_auto`.
   - A bid number that another tender already uses is left for a person.
   - A type a person set with "Mark as" is never changed by code.
7. **Live progress.** A worker sends a heartbeat at once whenever its progress is more than 3 seconds old, with a message such as "the AI service: window 12 of 40, 31 candidate items so far". The portal polls every 2.5 seconds while work runs. A failed job's reason is kept in `message`.
8. **The Steps tab is the tender's default view.** It walks the user through five steps:
   - add documents;
   - read and sort, with a live card per file;
   - requirements;
   - match against the company and its products;
   - go / no-go.

   "Start from documents" creates a tender with a placeholder title, which the GeM bid's own title then replaces.

## Consequences and limits

- With a remote provider, tender text leaves the office. Before real tenders go to one, O-08 must be answered and the provider's data settings checked: for Sarvam, no training on our data and the shortest retention available.
- The quote and number checks are unchanged, so an API model is held to the same rules as the local one. Its accuracy on our tenders has not been measured. E-03 covers the local model only.
- Fast-lane facts come from the text layer. A scanned first page gives no facts until the full read (with OCR) fills the dates through `gem_fields`, as before.
- The fast lane runs only when `TIP_FAST_LANE=1`, the default in deployment. The test settings leave it off, so older tests see the same jobs as before.
