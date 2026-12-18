// Mock API from the published contract examples. Labelled in the UI so nobody mistakes it for real analysis.
import cdrExample from "@contracts/examples/canonical-document.example.json";
import docExample from "@contracts/examples/document-metadata.example.json";
import checklistExample from "@contracts/examples/checklist-item.example.json";
import conflictExample from "@contracts/examples/conflict-record.example.json";
import reqExample from "@contracts/examples/extracted-requirement.example.json";
import statusExample from "@contracts/examples/processing-status.example.json";
import tenderExample from "@contracts/examples/tender.example.json";
import amendmentExample from "@contracts/examples/amendment.example.json";
import type { Amendment, CanonicalDocument, ComplianceResult, ChecklistItem, ConflictRecord, DocumentMetadata, ExtractedRequirement, ProcessingStatus, Tender } from "../contracts/generated";
import type { AiSettings, Api, Brief, CompanyEvidence, HistoryEntry, Pack, Product, ReviewState, Task, Trust, User } from "./client";
import complianceExample from "@contracts/examples/compliance-result.example.json";

const tenders: Tender[] = [tenderExample as Tender];
const docs: DocumentMetadata[] = [docExample as DocumentMetadata];
const reviewState: Record<string, ReviewState> = {};
const reviewHistory: Record<string, HistoryEntry[]> = {};
const req = reqExample as ExtractedRequirement;
const amendments: Amendment[] = [amendmentExample as unknown as Amendment];
const users: User[] = [{ user_id: "mock", display_name: "Mock user", roles: ["bid_desk"], is_active: true },
  { user_id: "u2", display_name: "Priya (pre-sales)", roles: ["presales"], is_active: true }];
const tasks: Task[] = [];
const packs: Pack[] = [];
const products: Product[] = [{ product_id: "p1", name: "SecureVault", oem: "Acme", model: "SV-9", category: "Appliance", notes: null,
  is_active: true, row_version: 1, documents: 1 }];
const results: ComplianceResult[] = [{ ...(complianceExample as unknown as ComplianceResult), row_version: 1, oem_state: "none", stale: false }];
const mappingJobs = new Map<string, ProcessingStatus>();
const evidence: CompanyEvidence[] = [
  { evidence_id: "e1", kind: "turnover", title: "FY 2024-25", fact: { amount: 90_000_000, period: "FY 2024-25" }, document_version_id: null,
    page: null, valid_from: null, valid_to: null, tags: [], product_id: null, expired: false, is_active: true, row_version: 1, updated_at: null },
  { evidence_id: "e2", kind: "certification", title: "ISO/IEC 27001:2022", fact: {}, document_version_id: null, page: null, valid_from: null,
    valid_to: "2025-06-30", tags: [], product_id: null, expired: true, is_active: true, row_version: 1, updated_at: null },
];
const chk = checklistExample as unknown as ChecklistItem;
const checklist: ChecklistItem[] = [
  chk,
  { ...chk, checklist_item_id: "cccccccc-cccc-4ccc-8ccc-ccccccccccc1", name: "Covering letter certifying compliance", serial: "1",
    form_ref: "Bidder to provide", status: "pending", owner: null, order_key: "0072.0001" },
  { ...chk, checklist_item_id: "cccccccc-cccc-4ccc-8ccc-ccccccccccc2", group: "eligibility_proof", name: "Audited financial statements",
    serial: "B1", form_ref: null, for_requirement: req.text, status: "pending", owner: null, sources: req.sources as ChecklistItem["sources"] },
];

let aiMock: AiSettings = { provider: "ollama", base_url: "", model: "gemma4:e4b", key_set: false, key_hint: null, use_for_extraction: true,
  use_for_summaries: true, use_for_compliance: false, parallel: 4, updated_at: null, updated_by_name: null, row_version: 0,
  providers: {
    ollama: { label: "Local model (Ollama on the worker)", base_url: "", model: "gemma4:e4b", needs_key: false, note: "Free and private, slow without a GPU." },
    sarvam: { label: "Sarvam AI", base_url: "https://api.sarvam.ai/v1", model: "sarvam-105b", needs_key: true, note: "Indian provider, pay as you go." },
    groq: { label: "Groq", base_url: "https://api.groq.com/openai/v1", model: "openai/gpt-oss-120b", needs_key: true, note: "Very fast." },
    gemini: { label: "Google Gemini", base_url: "https://generativelanguage.googleapis.com/v1beta/openai", model: "gemini-3.1-flash-lite", needs_key: true, note: "Google AI Studio key." },
    openai_compatible: { label: "Other OpenAI-compatible API", base_url: "", model: "", needs_key: true, note: "Any /chat/completions service." },
  } };

export const mockApi: Api = {
  async login() { return undefined; },
  async authOptions() { return { signup: true, google: false, two_step_required: false, sms_provider: "console", sms_dev: true, otp_channel: "email", code_fixed: false, password_reset: true }; },
  async signup() { return { next: "otp", challenge_id: "mock-challenge", phone_hint: "+91•••••3210", expires_in: 300, purpose: "enroll", dev_code: "123456" }; },
  async verifyOtp() {},
  async resendOtp() { return { next: "otp", challenge_id: "mock-challenge", phone_hint: "+91•••••3210", expires_in: 300, purpose: "login", dev_code: "123456" }; },
  async addPhone() { return { next: "otp", challenge_id: "mock-challenge", phone_hint: "+91•••••3210", expires_in: 300, purpose: "enroll", dev_code: "123456" }; },
  async verifyEmail() { return { next: "otp", challenge_id: "mock-challenge", channel: "email", phone_hint: "ja•••@example.test", expires_in: 300, purpose: "enroll", dev_code: "123456" }; },
  async forgotPassword(email: string) { return { next: "otp", challenge_id: "mock-challenge", channel: "email", phone_hint: email.replace(/^(..)[^@]*/, "$1•••"), expires_in: 300, purpose: "reset", dev_code: "123456" }; },
  async resetPassword() {},
  googleStartUrl: "#",
  async aiSettings() { return aiMock; },
  async saveAiSettings(s) {
    aiMock = { ...aiMock, ...s, base_url: s.base_url ?? aiMock.base_url, key_set: aiMock.key_set || !!s.api_key,
      key_hint: s.api_key ? `…${s.api_key.slice(-4)}` : aiMock.key_hint, row_version: aiMock.row_version + 1 };
    return aiMock;
  },
  async testAi() { return { ok: true, provider: aiMock.provider, model: aiMock.model, latency_ms: 420, detail: "Example data: no request was sent." }; },
  async documentSummaries() {
    return docs.map((d) => ({ document_version_id: d.document_version_id, doc_type: d.doc_type, type_source: "detected" as const,
      summary: { document_version_id: d.document_version_id, pages_total: 6, pages_read: 6, detected_type: d.doc_type, type_basis: "rules" as const,
        type_reason: "example", facts: [], ai_note: null,
        ai_summary: { text: "Example summary from contract examples, not a real document.", key_points: ["Example point"], provider: "mock",
          model: "mock", generated_at: new Date().toISOString() } } }));
  },
  async markAs(vid, docType) {
    const d = docs.find((x) => x.document_version_id === vid);
    if (d) d.doc_type = docType as DocumentMetadata["doc_type"];
  },
  async logout() {},
  async me() {
    return { user_id: "mock", display_name: "Mock user", roles: ["bid_desk", "manager", "admin"], permissions: ["tender.view", "tender.create", "document.upload",
      "tender.delete", "company.manage", "user.manage", "ai.configure", "requirement.review", "analysis.start", "checklist.update"] };
  },
  async tenders(includeArchived) {
    return { items: tenders.filter((t) => includeArchived || !t.archived_at), next_cursor: null };
  },
  async dashboard() {
    return { items: tenders.filter((t) => !t.archived_at).map((t) => ({ tender: t, documents: docs.length, parsed: docs.length, processing: false,
      requirements: 1, reviewed: reviewState[req.requirement_id] ? 1 : 0, mandatory: 1, disqualifying: 1, by_model: 0,
      by_category: { [req.category]: 1 }, conflicts_open: 1, conflicts_critical: 1 })) };
  },
  async archiveTender(id, archived) {
    const t = tenders.find((x) => x.tender_id === id) ?? tenders[0];
    t.archived_at = archived ? new Date().toISOString() : null;
    return t;
  },
  async conflicts() {
    return [conflictExample as ConflictRecord];
  },
  async conflictChecks() {
    return { checks: [{ attribute: "min_avg_turnover", label: "Minimum average annual turnover", gem: "₹12 crore", found: 1, agree: 0, differ: 1 }],
      checked_at: new Date().toISOString() };
  },
  async resolveConflict(_id, status, resolution) {
    return { ...(conflictExample as ConflictRecord), status, resolution };
  },
  async checklist() {
    return checklist;
  },
  async updateChecklistItem(iid, patch) {
    const i = checklist.findIndex((c) => c.checklist_item_id === iid);
    checklist[i] = { ...checklist[i], ...patch, row_version: (checklist[i].row_version ?? 1) + 1, updated_at: new Date().toISOString() };
    return checklist[i];
  },
  async createTender(t) {
    const n = { ...(tenderExample as Tender), ...t, tender_id: crypto.randomUUID(), state: "draft", created_at: new Date().toISOString() } as Tender;
    tenders.unshift(n);
    return n;
  },
  async tender(id) {
    return tenders.find((t) => t.tender_id === id) ?? tenders[0];
  },
  async documents() {
    return docs;
  },
  async upload(_id, file, docType) {
    const d = { ...(docExample as DocumentMetadata), document_version_id: crypto.randomUUID(), filename: file.name, doc_type: docType } as DocumentMetadata;
    docs.push(d);
    return d;
  },
  async jobs(tenderId) {
    const started = new Date(Date.now() - 95_000).toISOString();    // D-008: a job that started 95 s ago
    const mapping = mappingJobs.get(tenderId);
    return [{ ...(statusExample as ProcessingStatus), created_at: started, started_at: started }, ...(mapping ? [mapping] : [])];
  },
  async startJob() {
    return statusExample as ProcessingStatus;
  },
  async requirements() {
    return [{ ...req, review_status: reviewState[req.requirement_id]?.review_status ?? req.review_status }];
  },
  async canonical() {
    return cdrExample as unknown as CanonicalDocument;   // JSON imports widen literal types
  },
  async coverage(vid) {
    return { document_version_id: vid, parser: { name: "docling", version: "2.145.0" }, parsed_at: "2026-12-04T10:00:00Z", pages_total: 214, pages_ok: 214, failed_pages: [], no_text_pages: [], fallback_pages: [] };
  },
  async outline() {
    return [{ title: "2. Evaluation process", level: 1, page: 21, block_id: "m1" }, { title: "Table A - Technical and Functional Compliance Criteria", level: 2, page: 27, block_id: "b-27-1" },
      { title: "Annexure 02 - Evaluation Terms", level: 1, page: 76, block_id: "m2" }, { title: "A. Eligibility Criteria Compliance", level: 2, page: 76, block_id: "m3" }];
  },
  async reviews() {
    return [reviewState[req.requirement_id] ?? { requirement_id: req.requirement_id, review_status: "pending", reviewed_value: null,
      reviewed_by: null, reviewed_by_name: null, reviewed_at: null, row_version: 1, needs_review: true }];
  },
  async history(rid) {
    return reviewHistory[rid] ?? [];
  },
  async submitReview(review, rowVersion) {
    const prev = (await this.reviews(""))[0];
    const status = ({ approve: "approved", correct: "corrected", reject: "rejected" } as const)[review.action];
    const now = new Date().toISOString();
    reviewState[review.target_id] = { ...prev, review_status: status, reviewed_value: review.action === "correct" ? review.after ?? null : null,
      reviewed_by: "mock", reviewed_by_name: "Mock user", reviewed_at: now, row_version: rowVersion + 1, needs_review: false };
    const fb = { feedback_id: crypto.randomUUID(), organization_id: "mock", target_type: "requirement" as const, target_id: review.target_id,
      action: review.action, before: null, after: review.after ?? null, reason_code: review.reason_code ?? "none", comment: review.comment ?? null,
      reviewer_id: "mock", run_id: null, share_scope: "organization" as const, created_at: now };
    reviewHistory[review.target_id] = [...(reviewHistory[review.target_id] ?? []), { ...fb, reviewer_name: "Mock user" }];
    return fb;
  },
  contentUrl: () => null,
  async amendments() {
    return amendments;
  },
  async acknowledgeAmendment(aid, patch) {
    const i = amendments.findIndex((a) => a.amendment_id === aid);
    amendments[i] = { ...amendments[i], status: patch.status ?? "acknowledged", note: patch.note ?? amendments[i].note,
      row_version: (amendments[i].row_version ?? 1) + 1 };
    return amendments[i];
  },
  async versionChanges() {
    return null;
  },
  async transitions() {
    const t = tenders[0];
    return { state: t.state, row_version: 1, read_only: false, history: [],
      allowed: t.state === "analysis_ready" ? [{ to_state: "go_no_go_pending", label: "Ask for a go/no-go decision", permitted: true, blocked_by: [] }] : [] };
  },
  async transition(id, to) {
    const t = tenders.find((x) => x.tender_id === id) ?? tenders[0];
    t.state = to as typeof t.state;
    return t;
  },
  async eligibility() {
    return (await this.brief("")).eligibility;
  },
  async brief() {
    const items = [{ requirement_id: req.requirement_id, text: req.text, check: "turnover", status: "not_met" as const, threshold: "Rs. 12 crore",
      company_value: "Rs. 9 crore (average of 1 year(s))", evidence_ids: ["e1"], reason: "Only 1 of the last 3 years of turnover is recorded.",
      mandatory: true, disqualifying: true, page: 77, document_version_id: null }];
    const b: Brief = { tender: tenders[0], deadlines: [], eligibility: { items, counts: { met: 0, not_met: 1, data_not_found: 0, needs_review: 0 },
      assessed_on: "2026-07-20" }, conflicts: { open: 1, critical_open: 1, total: 1 }, checklist: { total: 3, done: 1 },
      reviews: { total: 1, reviewed: 0, pending_mandatory: 1, disqualifying: 1 }, amendments: { open: 1, total: 1 },
      blockers: [{ kind: "conflict", text: "Critical conflict open: gem.mse_relaxation", ref: "c" }], gaps: [], score_estimate: null, decisions: [] };
    return b;
  },
  async decide(_id, decision) {
    tenders[0].state = decision === "go" ? "in_preparation" : "no_go";
    return { decision_id: crypto.randomUUID(), tender: tenders[0] };
  },
  async companyEvidence() {
    return evidence;
  },
  async createEvidence(e) {
    const n: CompanyEvidence = { evidence_id: crypto.randomUUID(), document_version_id: null, page: null, valid_from: null, valid_to: null,
      tags: [], product_id: null, expired: false, is_active: true, row_version: 1, updated_at: null, ...e };
    evidence.push(n);
    return n;
  },
  async libraryDocuments() {
    const d = (filename: string, category: string, folder: string | null, valid_to: string | null = null) => ({ ...(docExample as DocumentMetadata),
      document_version_id: `lib-${filename}`, tender_id: null, doc_type: "company_document" as const, filename, product_id: null, parsed: true, passages: 8,
      category, folder, valid_to, category_source: "rules" as const, tender_ids: [] });
    return [{ ...(docExample as DocumentMetadata), tender_id: null, doc_type: "product_document" as const, filename: "SV-9 datasheet.pdf",
      product_id: "p1", parsed: true, passages: 12, category: "product", folder: null, tender_ids: [] },
      d("ISO 27001 certificate.pdf", "certifications", "Company docs/Certificates", "2027-03-14"),
      d("CMMI L3.pdf", "certifications", "Company docs/Certificates", "2025-11-30"),
      d("Balance Sheet FY24.pdf", "financial", "Company docs/Financials/2023-24"),
      d("CA turnover certificate.pdf", "financial", "Company docs/Financials"),
      d("PO SBI 2023.pdf", "experience", "Company docs/Orders"),
      d("Certificate of Incorporation.pdf", "registration", "Company docs/Legal"),
      d("Non blacklisting undertaking.pdf", "legal", "Company docs/Legal")];
  },
  async uploadLibrary(file, docType) {
    return { ...(docExample as DocumentMetadata), document_version_id: crypto.randomUUID(), tender_id: null, filename: file.name, doc_type: docType };
  },
  async searchLibrary(q) {
    return [{ document_version_id: "v", filename: "SV-9 datasheet.pdf", doc_type: "product_document", product_id: "p1", page: 3,
      snippet: `Supports <b>${q}</b> with Active Directory`, rank: 0.4 }];
  },
  async products() {
    return products;
  },
  async createProduct(p) {
    const n: Product = { product_id: crypto.randomUUID(), name: p.name, oem: p.oem ?? null, model: p.model ?? null, category: p.category ?? null,
      notes: null, is_active: true, row_version: 1, documents: 0 };
    products.push(n);
    return n;
  },
  async startMapping(tenderId, subjectType) {
    const job: ProcessingStatus = { ...(statusExample as ProcessingStatus), job_id: crypto.randomUUID(), job_type: "map_compliance",
      state: "succeeded", stage: "done", progress: 1, message: null, created_at: new Date().toISOString() };
    mappingJobs.set(tenderId, job);
    if (subjectType === "company" && !results.some((r) => r.subject.type === "company")) {
      results.push({ ...results[0], result_id: crypto.randomUUID(), subject: { type: "company", id: "mock-company" } });
    }
    return job;
  },
  async complianceResults() {
    return results;
  },
  async reviewResult(rid, rv, review) {
    const i = results.findIndex((r) => r.result_id === rid);
    const status = ({ approve: "approved", correct: "corrected", reject: "rejected" } as const)[review.action];
    results[i] = { ...results[i], review_status: status, row_version: rv + 1 };
    return { review_status: status, row_version: rv + 1 };
  },
  async oem(ids, action) {
    const state = ({ request: "pending", confirm: "confirmed", clear: "none" } as const)[action];
    for (const r of results) if (ids.includes(r.result_id)) r.oem_state = state;
    return { updated: ids.length, oem_state: state };
  },
  async score(_id, req) {
    return { method: req.method, commercial_weight: req.commercial_weight ?? null, ours: req.ours ?? null, price_to_win: null, note: "Mock",
      bidders: req.bidders.map((b, i) => ({ ...b, rank: `H-${i + 1}`, score: 0 })) };
  },
  async exportFile(_id, kind) {
    return { blob: new Blob(["mock"]), filename: `mock-${kind}`, warnings: 0, rows: 1 };
  },
  async searchTenders(q) {
    return { items: tenders.filter((t) => t.title.toLowerCase().includes(q.toLowerCase())), next_cursor: null };
  },
  async users() {
    return users;
  },
  async createUser(u) {
    const n: User = { user_id: crypto.randomUUID(), display_name: u.display_name, roles: u.roles, is_active: true, email: u.email };
    users.push(n);
    return n;
  },
  async updateUser(uid, patch) {
    const i = users.findIndex((u) => u.user_id === uid);
    users[i] = { ...users[i], ...patch };
    return users[i];
  },
  async setPassword() {},
  async tasks(f) {
    return tasks.filter((t) => (!f.tender_id || t.tender_id === f.tender_id) && (!f.assignee || t.assignee_id === (f.assignee === "me" ? "mock" : f.assignee)));
  },
  async createTasks(t) {
    const made = (t.items.length ? t.items : [{ type: "none", id: "" }]).map((it) => ({ task_id: crypto.randomUUID(), tender_id: t.tender_id,
      tender_title: tenders[0].title, title: t.title || `Item ${it.id.slice(0, 6)}`, item_type: it.type, item_id: it.id || null, assignee_id: t.assignee_id,
      assignee_name: users.find((u) => u.user_id === t.assignee_id)?.display_name ?? null, created_by_name: "Mock user", due_at: t.due_at ?? null,
      state: "open" as const, note: null, row_version: 1, overdue: false, updated_at: null }));
    tasks.push(...made);
    return made;
  },
  async moveTask(id, to) {
    const t = tasks.find((x) => x.task_id === id)!;
    t.state = to;
    t.row_version += 1;
    return t;
  },
  async reassignTask(id, aid) {
    const t = tasks.find((x) => x.task_id === id)!;
    t.assignee_id = aid;
    return t;
  },
  async taskHistory() {
    return [];
  },
  async requestRetention(id, reason) {
    return { request_id: crypto.randomUUID(), tender_id: id, tender_title: null, reason, state: "pending", requested_by: "Mock user",
      requested_at: new Date().toISOString(), decided_at: null, decision_note: null };
  },
  async retentionRequests() {
    return [];
  },
  async decideRetention(id, approve) {
    return { request_id: id, tender_id: "", tender_title: null, reason: "", state: approve ? "approved" : "rejected", requested_by: null,
      requested_at: new Date().toISOString(), decided_at: new Date().toISOString(), decision_note: null };
  },
  async feedback() {
    return { items: [], by_reason: {}, by_extractor: {} };
  },
  async triage() {
    return { case_id: null };
  },
  async regressionCases() {
    return [];
  },
  async packs() {
    return packs;
  },
  async createPack(version, settings, notes) {
    const p: Pack = { pack_id: crypto.randomUUID(), version, settings, notes: notes ?? null, state: "draft", gate: null, gate_current: false,
      gate_passed: false, evaluated_at: null, activated_at: null };
    packs.push(p);
    return p;
  },
  async evaluatePack() {
    return statusExample as ProcessingStatus;
  },
  async activatePack(pid) {
    return packs.find((p) => p.pack_id === pid)!;
  },
  async rollbackPack() {
    return packs[0];
  },
  async updateEvidence(eid, patch) {
    const i = evidence.findIndex((x) => x.evidence_id === eid);
    evidence[i] = { ...evidence[i], ...patch, row_version: evidence[i].row_version + 1 } as CompanyEvidence;
    return evidence[i];
  },
  async deleteTender() {
    return { deleted: true, files_deleted: 0, documents: 0, requirements: 0 };
  },
  async trust(id) {
    return { tender_id: id, overall: "stop", score: 50, documents: [], checklist: { total: 32, done: 0 },
      requirements: { total: 1575, reviewed: 0, approved: 0, corrected: 0, rejected: 0, no_source: 1, verbatim: 897, loose: 677, disqualifying: 40 },
      checks: [
        { key: "read", label: "Every document read", state: "stop", detail: "Pre-bid replies could not be read. Its answers are missing.", action: "reread" },
        { key: "pages", label: "Every page read", state: "ok", detail: "221 of 221 pages.", action: null },
        { key: "quotes", label: "Every item has its quote", state: "ok", detail: "1,574 of 1,575 quotes found on their page by code.", action: null },
        { key: "ai", label: "AI double-check", state: "warn", detail: "Not run. Results come from fixed rules only.", action: "ai" },
        { key: "review", label: "Checked by your team", state: "warn", detail: "0 of 1,575 reviewed.", action: "review" },
        { key: "conflicts", label: "Conflicts settled", state: "warn", detail: "2 open.", action: "conflicts" }] } as Trust;
  },
  async searchTender(_id, q) {
    return { q, hits: [] };
  },
  async chat() {
    return [];
  },
  async ask(_id, question) {
    if (/^\s*(hi+|hello|hey|thanks?|thank you)\b[\s!.]*$/i.test(question)) {
      return { chat_id: crypto.randomUUID(), question, created_at: new Date().toISOString(), status: "chat", citations: [],
        short_answer: "Hi Mock! 👋 I've read this tender's documents and I'm happy to help.",
        answer: "Ask me anything about it, in your own words. Every answer shows the page it comes from.",
        follow_ups: ["What is the EMD and how is it paid?", "What are the key dates?", "What turnover and experience are needed?"] };
    }
    // Example data: a fixed answer in the real shape (direct answer first, then details). Real questions need the hub.
    const cite = { passage: 1, quote: "average annual turnover of Rs. 12 Crore (MSE / Start-ups – Rs. 7.50 Crores)", verified: true,
      document_version_id: docs[0].document_version_id, filename: docs[0].filename, doc_type: "rfp", page: 77, bbox: null };
    return { follow_ups: ["When must the EMD be submitted?", "Are MSEs exempt from the EMD?", "Can it be paid online?"], chat_id: crypto.randomUUID(), question, created_at: new Date().toISOString(), status: "supported",
      short_answer: "The EMD is Rs. 1 crore, paid by bank guarantee or online [1].",
      answer: "- Micro and small enterprises and startups do not pay it [1].\n- The bid security must stay valid for 8 months [1, 2].\n(Example data: real questions need the hub.)",
      citations: [cite] };
  },
  async searchAll(q) {
    const t = tenders[0];
    return { q, tenders: tenders.filter((x) => x.title.toLowerCase().includes(q.toLowerCase())).map((x) => ({ tender_id: x.tender_id, title: x.title,
      reference: x.reference ?? null, buyer: x.buyer ?? null, state: x.state })),
      requirements: t ? [{ requirement_id: "r1", tender_id: t.tender_id, tender_title: t.title, category: "eligibility", page: 12,
        text: `The bidder must have an average annual turnover of Rs. 12 crore (${q}).` }] : [],
      passages: t ? [{ document_version_id: "v", page: 40, filename: "RFP.pdf", tender_id: t.tender_id, tender_title: t.title, doc_type: "rfp",
        snippet: `The Earnest Money Deposit of Rs. 15,00,000 … [[${q}]] … through the GeM portal.` }] : [],
      company: [{ document_version_id: "lib-ISO", filename: "ISO 27001 certificate.pdf", category: "certifications", folder: "Company docs/Certificates" }] };
  },
  async setCategory(_vid, category) {
    return { category };
  },
  async tenderLibrary() {
    return [{ document_version_id: "lib-ISO 27001 certificate.pdf", document_id: "d1", filename: "ISO 27001 certificate.pdf", category: "certifications",
      folder: "Company docs/Certificates", valid_to: "2027-03-14", linked_at: new Date().toISOString() },
      { document_version_id: "lib-Balance Sheet FY24.pdf", document_id: "d2", filename: "Balance Sheet FY24.pdf", category: "financial",
        folder: "Company docs/Financials/2023-24", valid_to: null, linked_at: new Date().toISOString() }];
  },
  async linkLibrary(_id, ids) {
    return { changed: ids.length };
  },
};
