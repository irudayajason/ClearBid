// One interface, two implementations: the real hub API and a mock built from contracts/examples.
// Screens depend only on this interface, so Jason can build them before the AI pipeline exists.
import type { Amendment, CanonicalDocument, ComplianceResult, ChecklistItem, ConflictRecord, DocumentMetadata, Error as Problem, ExtractedRequirement, FeedbackCorrection, ProcessingStatus, Tender } from "../contracts/generated";

export type TwoStep = { enabled: boolean; required: boolean; pending: boolean; phone_hint: string | null; channel?: "sms" | "email" };
export type Me = { user_id: string; display_name: string; roles: string[]; permissions: string[]; email?: string; google_linked?: boolean;
  email_verified?: boolean; two_step?: TwoStep };
// D-017: sign-up, Google and the mobile one-time code.
// D-019: codes can go by email instead (otp_channel), and with email a forgotten password is reset by an emailed code.
export type AuthOptions = { signup: boolean; google: boolean; two_step_required: boolean; sms_provider: string; sms_dev: boolean;
  otp_channel?: "sms" | "email"; code_fixed?: boolean; password_reset?: boolean };
export type OtpChallenge = { next: "otp"; challenge_id: string; phone_hint: string; expires_in: number; purpose: "login" | "enroll" | "reset";
  channel?: "sms" | "email"; dev_code?: string; first_account?: boolean };
export type LoginStep = OtpChallenge | { next: "enroll" } | undefined;
export type NewAccount = { display_name: string; email: string; password: string; phone?: string };
// D-016: AI provider settings. The key is write-only: the portal only learns whether one is set and its last characters.
export type AiProviderId = "ollama" | "sarvam" | "groq" | "gemini" | "openai_compatible";
export type AiProviderInfo = { label: string; base_url: string; model: string; needs_key: boolean; note: string };
export type AiSettings = { provider: AiProviderId; base_url: string; model: string; key_set: boolean; key_hint: string | null;
  use_for_extraction: boolean; use_for_summaries: boolean; use_for_compliance: boolean; parallel: number; updated_at: string | null;
  updated_by_name: string | null; row_version: number; providers: Record<AiProviderId, AiProviderInfo> };
export type AiSettingsIn = { provider: AiProviderId; model: string; base_url?: string | null; api_key?: string | null; clear_key?: boolean;
  use_for_extraction: boolean; use_for_summaries: boolean; use_for_compliance: boolean; parallel: number };
export type AiTest = { ok: boolean; provider: string; model: string; latency_ms: number; detail: string };
// D-016: the upload fast lane, per document version.
export type Fact = { field: string; label: string; value: string; normalized?: string | null; page: number; quote: string };
export type FastLaneSummary = { document_version_id: string; pages_total: number; pages_read: number; detected_type: string | null;
  type_basis: "rules" | "model" | "none"; type_reason: string | null; facts: Fact[];
  ai_summary: { text: string; key_points: string[]; provider: string; model: string; generated_at: string } | null; ai_note?: string | null };
export type DocSummaryRow = { document_version_id: string; doc_type: string; type_source: "user" | "detected" | "pending"; summary: FastLaneSummary | null };
export type Page<T> = { items: T[]; next_cursor: string | null };
// Inline OpenAPI response (contract 1.1.0, GET /document-versions/{id}/coverage); not one of the generated JSON Schemas.
export type Coverage = {
  document_version_id: string;
  parser?: { name: string; version: string };
  pages_total: number;
  pages_ok: number;
  failed_pages: number[];
  no_text_pages: number[];
  fallback_pages: number[];
  ocr_pages?: number[];     // 1.8.0, D-009
  parsed_at?: string;
};
// Inline OpenAPI shapes of contract 1.2.0 (decision D-002); not generated JSON Schemas.
export type ReviewState = {
  requirement_id: string;
  review_status: "pending" | "approved" | "corrected" | "rejected";
  reviewed_value: { value: unknown; unit?: string | null; note?: string } | null;
  reviewed_by: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  row_version: number;
  needs_review: boolean;
};
export type OutlineEntry = { title: string; level: number; page: number; block_id: string };
export type ReasonCode = "none" | "wrong_value" | "wrong_category" | "missed_item" | "false_item" | "bad_evidence" | "parse_error" | "ocr_error" | "other";
export type ReviewRequest = {
  target_id: string;
  action: "approve" | "correct" | "reject";
  after?: { value: unknown; unit?: string | null; note?: string } | null;
  reason_code?: ReasonCode;
  comment?: string | null;
};
export type HistoryEntry = FeedbackCorrection & { reviewer_name: string };
// Inline OpenAPI shapes of contract 1.6.0 (decision D-006).
export type DashboardRow = {
  tender: Tender; documents: number; parsed: number; processing: boolean; requirements: number; reviewed: number;
  mandatory: number; disqualifying: number; by_model: number; by_category: Record<string, number>;
  conflicts_open: number; conflicts_critical: number;
  tasks_open?: number; tasks_overdue?: number; checklist_done?: number; checklist_total?: number;   // 1.12.0, D-013
};
export type ConflictCheck = { attribute: string; label: string; gem: string; found: number; agree: number; differ: number };
export type ConflictChecks = { checks: ConflictCheck[]; checked_at: string | null };
export type ConflictStatus = "open" | "resolved" | "raised_prebid";
// Contract 1.7.0 (decision D-007): what a person may change on a checklist item.
export type ChecklistStatus = ChecklistItem["status"];
export type ChecklistPatch = { status?: ChecklistStatus; owner?: string | null; note?: string | null; row_version?: number };
// Contract 1.9.0 (decision D-010, FR-22): corrigendum amendments and document version differences.
export type AmendmentPatch = { status?: "open" | "acknowledged"; note?: string | null; row_version?: number; apply_date?: boolean };
export type ChangedItem = { requirement_id: string; text: string; page: number | null; review_status: string };
export type VersionChanges = {
  old_version_id: string; new_version_id: string; unchanged: number;
  changed: { before: ChangedItem; after: ChangedItem; similarity: number }[]; added: ChangedItem[]; removed: ChangedItem[];
  counts: { changed: number; added: number; removed: number };
};
// Contract 1.10.0 (decision D-011): lifecycle, eligibility, brief, decision, company evidence.
export type Move = { to_state: string; label: string; permitted: boolean; blocked_by: string[]; needs_reason?: boolean;
  needs_portal_reference?: boolean; via?: "decision" };
export type HistoryMove = { from_state: string; to_state: string; reason: string | null; portal_reference: string | null; actor: string | null; at: string };
export type Transitions = { state: string; row_version: number; allowed: Move[]; history: HistoryMove[]; read_only: boolean };
export type EligibilityStatus = "met" | "not_met" | "data_not_found" | "needs_review";
export type EligibilityItem = { requirement_id: string; text: string; check: string; status: EligibilityStatus; threshold: string | null;
  company_value: string | null; evidence_ids: string[]; reason: string; mandatory: boolean; disqualifying: boolean; page: number | null;
  document_version_id: string | null };
export type Eligibility = { items: EligibilityItem[]; counts: Record<EligibilityStatus, number>; assessed_on: string };
export type BriefLine = { kind: string; text: string; ref: string };
export type Brief = {
  tender: Tender; deadlines: { field: string; label: string; at: string; days_left: number; passed: boolean }[];
  eligibility: Eligibility; conflicts: { open: number; critical_open: number; total: number };
  checklist: { total: number; done: number }; reviews: { total: number; reviewed: number; pending_mandatory: number; disqualifying: number };
  amendments: { open: number; total: number }; blockers: BriefLine[]; gaps: BriefLine[]; score_estimate: number | null;
  decisions: { decision: "go" | "no_go"; rationale: string; override_reason: string | null; decided_by: string; decided_at: string }[];
};
export type EvidenceKind = "turnover" | "net_worth" | "incorporation" | "registration" | "certification" | "purchase_order" |
  "completion_certificate" | "employee_count" | "financial_statement" | "other";
export type CompanyEvidence = {
  evidence_id: string; kind: EvidenceKind; title: string;
  fact: { amount?: number; period?: string; date?: string; count?: number; client?: string; scope?: string; value_text?: string };
  document_version_id: string | null; page: number | null; valid_from: string | null; valid_to: string | null; tags: string[];
  product_id: string | null; expired: boolean; is_active: boolean; row_version: number; updated_at: string | null;
};
export type NewEvidence = Pick<CompanyEvidence, "kind" | "title" | "fact"> &
  Partial<Pick<CompanyEvidence, "valid_from" | "valid_to" | "tags" | "product_id" | "document_version_id" | "page">>;
// Contract 1.11.0 (decision D-012): evidence library, products, compliance mapping, review, OEM, scoring, exports.
export type LibraryDocument = DocumentMetadata & { product_id: string | null; parsed: boolean; passages: number;
  category?: string; folder?: string | null; valid_to?: string | null; category_source?: "rules" | "user" | null; tender_ids?: string[] };
// D-018: delete, trust report, search inside a tender, questions about it, one search box, company folders.
export type TrustCheck = { key: string; label: string; state: "ok" | "warn" | "stop" | "wait"; detail: string; action: string | null };
export type TrustDoc = { document_version_id: string; filename: string; doc_type: string; type_source: string;
  state: "read" | "reading" | "failed" | "waiting" | "not_pdf"; pages_total: number | null; pages_ok: number | null; failed_pages: number[];
  ai_checked: boolean; requirements: number };
export type Trust = { tender_id: string; overall: TrustCheck["state"]; score: number; checks: TrustCheck[]; documents: TrustDoc[];
  requirements: { total: number; reviewed: number; approved: number; corrected: number; rejected: number; no_source: number;
    verbatim: number; loose: number; disqualifying: number }; checklist: { total: number; done: number } };
export type DocHit = { document_version_id: string; filename: string; doc_type: string; page: number; bbox: number[] | null; snippet: string; rank: number };
export type Citation = { passage: number; quote: string; verified: boolean; document_version_id: string; filename: string; doc_type: string;
  page: number; bbox: number[] | null };
export type ChatTurn = { chat_id: string; question: string; asked_by?: string; created_at: string;
  status: "supported" | "unsupported" | "not_found" | "no_answer" | "chat"; short_answer?: string; answer: string; citations: Citation[]; dropped_quotes?: number;
  follow_ups?: string[];
  provider?: string; model?: string; latency_ms?: number; passages_used?: number };
export type SearchAll = { q: string;
  tenders: { tender_id: string; title: string; reference: string | null; buyer: string | null; state: string }[];
  requirements: { requirement_id: string; tender_id: string; tender_title: string; category: string; text: string; page: number | null }[];
  passages: { document_version_id: string; page: number; filename: string; tender_id: string | null; tender_title: string | null; doc_type: string; snippet: string }[];
  company: { document_version_id: string; filename: string; category: string; folder: string | null }[] };
export type TenderLibraryDoc = { document_version_id: string; document_id: string; filename: string; category: string; folder: string | null;
  valid_to: string | null; linked_at: string; read_status?: "ready" | "reading" | "failed" | "not_searchable" };
export type SearchHit = { document_version_id: string; filename: string; doc_type: string; product_id: string | null; page: number; snippet: string; rank: number };
export type Product = { product_id: string; name: string; oem: string | null; model: string | null; category: string | null; notes: string | null;
  is_active: boolean; row_version: number; documents: number };
export type ComplianceStatus = ComplianceResult["status"];
export type ComplianceReview = { action: "approve" | "correct" | "reject"; status?: ComplianceStatus; remark?: string; reason_code?: ReasonCode; comment?: string };
export type ScoreBidder = { name: string; technical: number; price: number };
export type ScoreRequest = { method: "qcbs" | "l1"; commercial_weight?: number; bidders: ScoreBidder[]; rule_requirement_id: string; ours?: string };
export type ScoreResult = { method: string; commercial_weight: number | null; ours: string | null; price_to_win: number | null; note: string;
  bidders: (ScoreBidder & { tech_part?: number; price_part?: number; score?: number; rank: string })[] };
export type ExportKind = "compliance_xlsx" | "compliance_docx" | "json_bundle";
export type ExportFile = { blob: Blob; filename: string; warnings: number; rows: number | null };
// Contract 1.12.0 (decision D-013): users, tasks, retention.
export type User = { user_id: string; display_name: string; roles: string[]; is_active: boolean; email?: string; department?: string | null; two_step?: boolean };
export type TaskState = "open" | "in_progress" | "submitted" | "approved" | "rejected" | "reopened" | "cancelled";
export type Task = { task_id: string; tender_id: string; tender_title: string | null; title: string; item_type: string; item_id: string | null;
  assignee_id: string; assignee_name: string | null; created_by_name: string | null; due_at: string | null; state: TaskState; note: string | null;
  row_version: number; overdue: boolean; updated_at: string | null };
export type TaskEvent = { from_state: string | null; to_state: string; actor: string; comment: string | null; at: string };
export type NewTasks = { tender_id: string; assignee_id: string; due_at?: string | null; items: { type: string; id: string }[]; title?: string; note?: string };
export type RetentionRequest = { request_id: string; tender_id: string; tender_title: string | null; reason: string; state: string;
  requested_by: string | null; requested_at: string; decided_at: string | null; decision_note: string | null; files_deleted?: number };
// Contract 1.13.0 (decision D-014): triage, regression set, intelligence packs.
export type FeedbackItem = { feedback_id: string; target_type: string; target_id: string; action: string; reason_code: string; comment: string | null;
  before: unknown; after: unknown; reviewer: string; created_at: string; triage_state: "new" | "regression" | "dismissed"; triage_note: string | null;
  target_text: string | null; category: string | null; modality: string | null; found_by: string[] | null; tender_id: string | null;
  source: { document_version_id: string; page: number; quote: string } | null };
export type FeedbackList = { items: FeedbackItem[]; by_reason: Record<string, number>; by_extractor: Record<string, number> };
export type Expected = { present: boolean; category?: string; modality?: string; disqualifying?: boolean };
export type RegressionCase = { case_id: string; document_version_id: string; page: number; quote: string; expected: Expected; feedback_id: string | null };
export type Pack = { pack_id: string; version: string; settings: Record<string, unknown>; notes: string | null; state: "draft" | "active" | "retired";
  gate: { passed: number; failed: number; total: number } | null; gate_current: boolean; gate_passed: boolean; evaluated_at: string | null;
  activated_at: string | null };
export type NewTender = { title: string; reference?: string | null; buyer?: string | null; portal?: "gem" | "buyer_site" | "other"; title_auto?: boolean };

export interface Api {
  login(email: string, password: string): Promise<LoginStep>;
  authOptions(): Promise<AuthOptions>;
  signup(a: NewAccount): Promise<OtpChallenge>;
  verifyOtp(challengeId: string, code: string): Promise<void>;
  resendOtp(challengeId: string): Promise<OtpChallenge>;
  addPhone(phone: string): Promise<OtpChallenge>;
  verifyEmail(): Promise<OtpChallenge>;
  forgotPassword(email: string): Promise<OtpChallenge>;
  resetPassword(challengeId: string, code: string, password: string): Promise<void>;
  googleStartUrl: string;
  aiSettings(): Promise<AiSettings>;
  saveAiSettings(s: AiSettingsIn): Promise<AiSettings>;
  testAi(): Promise<AiTest>;
  documentSummaries(tenderId: string): Promise<DocSummaryRow[]>;
  markAs(versionId: string, docType: string): Promise<void>;
  logout(): Promise<void>;
  me(): Promise<Me>;
  tenders(includeArchived?: boolean): Promise<Page<Tender>>;
  dashboard(): Promise<{ items: DashboardRow[] }>;
  archiveTender(tenderId: string, archived: boolean): Promise<Tender>;
  conflicts(tenderId: string): Promise<ConflictRecord[]>;
  conflictChecks(tenderId: string): Promise<ConflictChecks>;
  resolveConflict(conflictId: string, status: ConflictStatus, resolution: string): Promise<ConflictRecord>;
  checklist(tenderId: string): Promise<ChecklistItem[]>;
  updateChecklistItem(itemId: string, patch: ChecklistPatch): Promise<ChecklistItem>;
  createTender(t: NewTender): Promise<Tender>;
  tender(id: string): Promise<Tender>;
  documents(tenderId: string): Promise<DocumentMetadata[]>;
  upload(tenderId: string, file: File, docType: string, supersedes?: string): Promise<DocumentMetadata>;
  jobs(tenderId: string): Promise<ProcessingStatus[]>;
  startJob(tenderId: string, jobType: "parse_document" | "extract_requirements" | "reconcile_requirements", versionIds: string[]): Promise<ProcessingStatus>;
  requirements(tenderId: string): Promise<ExtractedRequirement[]>;
  canonical(versionId: string): Promise<CanonicalDocument>;
  coverage(versionId: string): Promise<Coverage | null>;
  outline(versionId: string): Promise<OutlineEntry[]>;
  reviews(tenderId: string): Promise<ReviewState[]>;
  history(requirementId: string): Promise<HistoryEntry[]>;
  submitReview(review: ReviewRequest, rowVersion: number): Promise<FeedbackCorrection>;
  contentUrl(versionId: string): string | null;
  amendments(tenderId: string): Promise<Amendment[]>;
  acknowledgeAmendment(amendmentId: string, patch: AmendmentPatch): Promise<Amendment>;
  versionChanges(versionId: string): Promise<VersionChanges | null>;
  transitions(tenderId: string): Promise<Transitions>;
  transition(tenderId: string, toState: string, rowVersion: number, extra?: { reason?: string; portal_reference?: string }): Promise<Tender>;
  eligibility(tenderId: string): Promise<Eligibility>;
  brief(tenderId: string): Promise<Brief>;
  decide(tenderId: string, decision: "go" | "no_go", rationale: string, overrideReason?: string): Promise<{ decision_id: string; tender: Tender }>;
  companyEvidence(includeInactive?: boolean): Promise<CompanyEvidence[]>;
  createEvidence(e: NewEvidence): Promise<CompanyEvidence>;
  updateEvidence(id: string, patch: Partial<NewEvidence> & { is_active?: boolean; row_version: number }): Promise<CompanyEvidence>;
  libraryDocuments(): Promise<LibraryDocument[]>;
  uploadLibrary(file: File, docType: "company_document" | "product_document", productId?: string,
    extra?: { folder?: string; tenderId?: string }): Promise<DocumentMetadata & { category?: string; folder?: string | null; duplicate?: boolean }>;
  deleteTender(tenderId: string, confirmTitle: string): Promise<{ deleted: boolean; files_deleted: number; documents: number; requirements: number }>;
  trust(tenderId: string): Promise<Trust>;
  searchTender(tenderId: string, q: string): Promise<{ q: string; hits: DocHit[] }>;
  chat(tenderId: string): Promise<ChatTurn[]>;
  ask(tenderId: string, question: string): Promise<ChatTurn>;
  searchAll(q: string): Promise<SearchAll>;
  setCategory(versionId: string, category: string, validTo?: string | null): Promise<{ category: string }>;
  tenderLibrary(tenderId: string): Promise<TenderLibraryDoc[]>;
  linkLibrary(tenderId: string, versionIds: string[], linked: boolean): Promise<{ changed: number }>;
  searchLibrary(q: string): Promise<SearchHit[]>;
  products(): Promise<Product[]>;
  createProduct(p: { name: string; oem?: string | null; model?: string | null; category?: string | null }): Promise<Product>;
  startMapping(tenderId: string, subjectType: "product" | "company", subjectId?: string, categories?: string[]): Promise<{ job_id: string }>;
  complianceResults(tenderId: string): Promise<ComplianceResult[]>;
  reviewResult(resultId: string, rowVersion: number, review: ComplianceReview): Promise<{ review_status: string; row_version: number }>;
  oem(resultIds: string[], action: "request" | "confirm" | "clear", documentVersionId?: string, note?: string): Promise<{ updated: number; oem_state: string }>;
  score(tenderId: string, req: ScoreRequest): Promise<ScoreResult>;
  exportFile(tenderId: string, kind: ExportKind, onlyReviewed?: boolean): Promise<ExportFile>;
  searchTenders(q: string): Promise<Page<Tender>>;
  users(): Promise<User[]>;
  createUser(u: { email: string; display_name: string; roles: string[]; password: string }): Promise<User>;
  updateUser(id: string, patch: { display_name?: string; roles?: string[]; is_active?: boolean }): Promise<User>;
  setPassword(id: string, password: string): Promise<void>;
  tasks(filter: { tender_id?: string; assignee?: string; state?: string; overdue?: boolean }): Promise<Task[]>;
  createTasks(t: NewTasks): Promise<Task[]>;
  moveTask(id: string, toState: TaskState, comment?: string, rowVersion?: number): Promise<Task>;
  reassignTask(id: string, assigneeId: string, dueAt?: string | null): Promise<Task>;
  taskHistory(id: string): Promise<TaskEvent[]>;
  requestRetention(tenderId: string, reason: string): Promise<RetentionRequest>;
  retentionRequests(): Promise<RetentionRequest[]>;
  decideRetention(id: string, approve: boolean, note?: string): Promise<RetentionRequest>;
  feedback(state?: string): Promise<FeedbackList>;
  triage(feedbackId: string, state: "new" | "regression" | "dismissed", expected?: Expected, note?: string): Promise<{ case_id: string | null }>;
  regressionCases(): Promise<RegressionCase[]>;
  packs(): Promise<Pack[]>;
  createPack(version: string, settings: Record<string, unknown>, notes?: string): Promise<Pack>;
  evaluatePack(packId: string): Promise<ProcessingStatus>;
  activatePack(packId: string): Promise<Pack>;
  rollbackPack(): Promise<Pack>;
}

export class ApiError extends Error {
  constructor(public problem: Problem) {
    super(problem.title);
  }
}

const BASE = "/api/v1";

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const r = await fetch(BASE + path, { credentials: "same-origin", ...init });
  if (!r.ok) {
    const body = await r.json().catch(() => ({ title: r.statusText, status: r.status, code: "E_INTERNAL", type: "about:blank" }));
    throw new ApiError(body as Problem);
  }
  return (r.status === 204 ? undefined : await r.json()) as T;
}

const json = (body: unknown): RequestInit => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const httpApi: Api = {
  login: (email, password) => call<LoginStep>("/auth/login", json({ email, password })),
  authOptions: () => call("/auth/options"),
  signup: (a) => call("/auth/signup", json(a)),
  verifyOtp: (cid, code) => call("/auth/otp/verify", json({ challenge_id: cid, code })),
  resendOtp: (cid) => call("/auth/otp/resend", json({ challenge_id: cid })),
  addPhone: (phone) => call("/account/phone", json({ phone })),
  verifyEmail: () => call("/account/email/verify", { method: "POST" }),
  forgotPassword: (email) => call("/auth/password/forgot", json({ email })),
  resetPassword: (cid, code, password) => call("/auth/password/reset", json({ challenge_id: cid, code, password })),
  googleStartUrl: `${BASE}/auth/google/start`,
  aiSettings: () => call("/ai-settings"),
  saveAiSettings: (s) => call("/ai-settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(s) }),
  testAi: () => call("/ai-settings/test", { method: "POST" }),
  documentSummaries: (id) => call(`/tenders/${id}/document-summaries`),
  markAs: (vid, docType) => call(`/document-versions/${vid}/type`, json({ doc_type: docType })),
  logout: () => call("/auth/logout", { method: "POST" }),
  me: () => call("/users/me"),
  tenders: (includeArchived) => call(`/tenders${includeArchived ? "?include_archived=true" : ""}`),
  dashboard: () => call("/dashboard"),
  archiveTender: (id, archived) => call(`/tenders/${id}/archive`, json({ archived })),
  conflicts: (id) => call(`/tenders/${id}/conflicts`),
  conflictChecks: (id) => call(`/tenders/${id}/conflict-checks`),
  resolveConflict: (cid, status, resolution) => call(`/conflicts/${cid}/resolve`, json({ status, resolution })),
  checklist: (id) => call(`/tenders/${id}/checklist`),
  updateChecklistItem: (iid, patch) => call(`/checklist-items/${iid}`, json(patch)),
  createTender: (t) => call("/tenders", json(t)),
  tender: (id) => call(`/tenders/${id}`),
  documents: (id) => call(`/tenders/${id}/documents`),
  upload: (id, file, docType, supersedes) => {
    const f = new FormData();
    f.append("file", file);
    f.append("doc_type", docType);
    if (supersedes) f.append("supersedes_version_id", supersedes);
    return call(`/tenders/${id}/documents`, { method: "POST", body: f });
  },
  jobs: (id) => call(`/tenders/${id}/jobs`),
  startJob: (id, jobType, versionIds) => call(`/tenders/${id}/jobs`, json({ job_type: jobType, document_version_ids: versionIds })),
  requirements: (id) => call(`/tenders/${id}/requirements`),
  canonical: (vid) => call(`/document-versions/${vid}/canonical`),
  coverage: (vid) =>
    call<Coverage>(`/document-versions/${vid}/coverage`).catch((e) => {
      if (e instanceof ApiError && e.problem.code === "E_NOT_FOUND") return null; // not parsed yet
      throw e;
    }),
  outline: (vid) =>
    call<OutlineEntry[]>(`/document-versions/${vid}/outline`).catch((e) => {
      if (e instanceof ApiError && e.problem.code === "E_NOT_FOUND") return []; // not parsed yet
      throw e;
    }),
  reviews: (id) => call(`/tenders/${id}/reviews`),
  history: (rid) => call(`/requirements/${rid}/history`),
  submitReview: (review, rowVersion) =>
    call("/reviews", { method: "POST", headers: { "Content-Type": "application/json", "If-Match": String(rowVersion) }, body: JSON.stringify(review) }),
  contentUrl: (vid) => `${BASE}/document-versions/${vid}/content`,
  amendments: (id) => call(`/tenders/${id}/amendments`),
  acknowledgeAmendment: (aid, patch) => call(`/amendments/${aid}/acknowledge`, json(patch)),
  versionChanges: (vid) =>
    call<VersionChanges>(`/document-versions/${vid}/changes`).catch((e) => {
      if (e instanceof ApiError && e.problem.code === "E_NOT_FOUND") return null; // first version
      throw e;
    }),
  transitions: (id) => call(`/tenders/${id}/transitions`),
  transition: (id, to, rv, extra) =>
    call(`/tenders/${id}/transitions`, { method: "POST", headers: { "Content-Type": "application/json", "If-Match": String(rv) },
      body: JSON.stringify({ to_state: to, ...extra }) }),
  eligibility: (id) => call(`/tenders/${id}/eligibility`),
  brief: (id) => call(`/tenders/${id}/brief`),
  decide: (id, decision, rationale, override) => call(`/tenders/${id}/decision`, json({ decision, rationale, override_reason: override || null })),
  companyEvidence: (all) => call(`/company/evidence${all ? "?include_inactive=true" : ""}`),
  createEvidence: (e) => call("/company/evidence", json(e)),
  updateEvidence: (eid, patch) => call(`/company/evidence/${eid}`, json(patch)),
  libraryDocuments: () => call("/company/documents"),
  uploadLibrary: (file, docType, productId, extra) => {
    const f = new FormData();
    f.append("file", file);
    f.append("doc_type", docType);
    if (productId) f.append("product_id", productId);
    if (extra?.folder) f.append("folder", extra.folder);
    if (extra?.tenderId) f.append("tender_id", extra.tenderId);
    return call("/company/documents", { method: "POST", body: f });
  },
  deleteTender: (id, confirmTitle) => call(`/tenders/${id}`, { method: "DELETE", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirm_title: confirmTitle }) }),
  trust: (id) => call(`/tenders/${id}/trust`),
  searchTender: (id, q) => call(`/tenders/${id}/search?q=${encodeURIComponent(q)}`),
  chat: (id) => call(`/tenders/${id}/chat`),
  ask: (id, question) => call(`/tenders/${id}/chat`, json({ question })),
  searchAll: (q) => call(`/search?q=${encodeURIComponent(q)}`),
  setCategory: (vid, category, validTo) => call(`/company/documents/${vid}/category`, json({ category, valid_to: validTo || null })),
  tenderLibrary: (id) => call(`/tenders/${id}/library`),
  linkLibrary: (id, versionIds, linked) => call(`/tenders/${id}/library`, json({ document_version_ids: versionIds, linked })),
  searchLibrary: (q) => call(`/company/search?q=${encodeURIComponent(q)}`),
  products: () => call("/products"),
  createProduct: (p) => call("/products", json(p)),
  startMapping: (id, subjectType, subjectId, categories) =>
    call(`/tenders/${id}/compliance-runs`, json({ subject_type: subjectType, subject_id: subjectId, ...(categories ? { categories } : {}) })),
  complianceResults: (id) => call(`/tenders/${id}/compliance-results`),
  reviewResult: (rid, rv, review) =>
    call(`/compliance-results/${rid}/review`, { method: "POST", headers: { "Content-Type": "application/json", "If-Match": String(rv) },
      body: JSON.stringify(review) }),
  oem: (ids, action, documentVersionId, note) => call("/compliance-results/oem", json({ result_ids: ids, action, document_version_id: documentVersionId, note })),
  score: (id, req) => call(`/tenders/${id}/score-scenarios`, json(req)),
  exportFile: async (id, kind, onlyReviewed) => {
    const r = await fetch(`${BASE}/tenders/${id}/exports/${kind}${onlyReviewed ? "?only_reviewed=true" : ""}`, { method: "POST", credentials: "same-origin" });
    if (!r.ok) {
      const body = await r.json().catch(() => ({ title: r.statusText, status: r.status, code: "E_INTERNAL", type: "about:blank" }));
      throw new ApiError(body as Problem);
    }
    const m = /filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") ?? "");
    const rows = r.headers.get("X-Export-Rows");
    return { blob: await r.blob(), filename: m?.[1] ?? `export-${kind}`, warnings: Number(r.headers.get("X-Export-Warnings") ?? 0),
      rows: rows ? Number(rows) : null };
  },
  searchTenders: (q) => call(`/tenders?include_archived=true&q=${encodeURIComponent(q)}`),
  users: () => call("/users"),
  createUser: (u) => call("/users", json(u)),
  updateUser: (uid, patch) => call(`/users/${uid}`, json(patch)),
  setPassword: (uid, password) => call(`/users/${uid}/password`, json({ password })),
  tasks: (f) => {
    const q = new URLSearchParams();
    if (f.tender_id) q.set("tender_id", f.tender_id);
    if (f.assignee) q.set("assignee", f.assignee);
    if (f.state) q.set("state", f.state);
    if (f.overdue) q.set("overdue", "true");
    return call(`/tasks?${q}`);
  },
  createTasks: (t) => call("/tasks", json(t)),
  moveTask: (tid, to, comment, rv) => call(`/tasks/${tid}/transitions`, json({ to_state: to, comment: comment || null, row_version: rv })),
  reassignTask: (tid, aid, due) => call(`/tasks/${tid}/assign`, json({ assignee_id: aid, due_at: due || null })),
  taskHistory: (tid) => call(`/tasks/${tid}/history`),
  requestRetention: (id, reason) => call(`/tenders/${id}/retention-requests`, json({ reason })),
  retentionRequests: () => call("/retention-requests"),
  decideRetention: (rid, approve, note) => call(`/retention-requests/${rid}/decide`, json({ approve, note: note || null })),
  feedback: (state) => call(`/feedback${state ? `?state=${state}` : ""}`),
  triage: (fid, state, expected, note) => call(`/feedback/${fid}/triage`, json({ state, expected, note })),
  regressionCases: () => call("/regression-cases"),
  packs: () => call("/packs"),
  createPack: (version, settings, notes) => call("/packs", json({ version, settings, notes })),
  evaluatePack: (pid) => call(`/packs/${pid}/evaluate`, { method: "POST" }),
  activatePack: (pid) => call(`/packs/${pid}/activate`, { method: "POST" }),
  rollbackPack: () => call("/packs/rollback", { method: "POST" }),
};
