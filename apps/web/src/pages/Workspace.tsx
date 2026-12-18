// Tender workspace (T-401, P3-04, redesign 17 Nov 2026). The tender's own page is the centre of the screen; its
// documents and section outline sit on the left, and the requirements found in it sit on the right like margin notes.
// Selecting a requirement opens its page with the quote highlighted and the review panel under the item.
// P4-02: three tabs - Overview (the tender at a glance), Documents and requirements (the page with its margin notes),
// Conflicts (what the documents disagree about). A new tender opens on the documents tab, a read one on the overview.
// P4-03 (D-007): a Checklist tab - what the bid must contain, with status and owner (FR-31, FR-32).
// D-008: under each document, how long it took to read and to check with the model.
// P4-04 (D-010): a Changes tab - corrigendum amendments with the items they touch, and new document versions.
// P6a (D-011): a Decision tab - lifecycle moves, the go/no-go brief, eligibility against company records.
// P5 (D-012): a Compliance tab - mapping against our documents, review, OEM sign-off, scoring, exports.
// P6b (D-013): a Tasks tab - assign items to people with a due date; closed tenders are read-only.
// D-016: a Steps tab (the default) - the guided path: add documents, read and sort, requirements, match, go/no-go,
// with a live card per file (type, facts from the GeM bid, a short AI summary labelled as AI).
// D-018: tabs follow the bid pipeline (steps, overview, requirements, changes, evidence, compliance, decision, checklist);
// "Ask AI" and "Search" open from the header; the trust card says what was verified; a manager can delete the tender.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError, MOCK, type Me } from "../api";
import type { AmendmentPatch, ChecklistPatch, Citation, ConflictCheck, ConflictStatus, Coverage, DocHit, DocSummaryRow, HistoryEntry, OutlineEntry, ReviewState, Trust } from "../api/client";
import { AskPanel } from "../components/AskPanel";
import { DocSearch } from "../components/DocSearch";
import { TrustCard } from "../components/TrustCard";
import { TenderLibraryPanel } from "../components/TenderLibraryPanel";
import { ConfirmDialog } from "../components/ui";
import { ChangesPanel } from "../components/ChangesPanel";
import { GuidedPanel } from "../components/GuidedPanel";
import { BubbleNav } from "../components/BubbleNav";
import { Countdown } from "../components/motion";
import { ComplianceExports, CompliancePanel } from "../components/CompliancePanel";
import { TasksPanel } from "../components/TasksPanel";
import { DecisionPanel } from "../components/DecisionPanel";
import { ChecklistPanel, checklistProgress } from "../components/ChecklistPanel";
import { ConflictsPanel } from "../components/ConflictsPanel";
import { TenderOverview } from "../components/TenderOverview";
import { CoverageLine } from "../components/CoverageLine";
import { DocumentViewer } from "../components/DocumentViewer";
import { JobTimes } from "../components/JobTimes";
import { Outline } from "../components/Outline";
import { RequirementList } from "../components/RequirementList";
import { ReviewPanel } from "../components/ReviewPanel";
import { verificationLabel } from "../components/verification";
import type { Amendment, ChecklistItem, ConflictRecord, DocumentMetadata, EvidenceReference, ExtractedRequirement, ProcessingStatus, Tender } from "../contracts/generated";
import { fmtDate, STATE_LABEL, STATE_TONE } from "./Tenders";

const DOC_TYPES: [string, string][] = [["auto", "Detect automatically"], ["rfp", "RFP"], ["bid_document", "GeM bid document"], ["corrigendum", "Corrigendum or addendum"],
  ["prebid_reply", "Pre-bid replies"], ["annexure", "Annexure"], ["commercial_template", "Commercial template"],
  ["oem_confirmation", "OEM confirmation"], ["other", "Other"]];
const POLL_MS = 2500;
type Box = [number, number, number, number];

export function Workspace({ me }: { me: Me }) {
  const { id = "" } = useParams();
  const [tender, setTenderState] = useState<Tender | null>(null);
  // A refresh that started before an action (archive, a move, a date change) may finish after it and would put the
  // old tender back. Loads and actions take increasing numbers; a load is shown only if nothing newer was shown already.
  const loadSeq = useRef(0);
  const shownSeq = useRef(0);
  const setTender = useCallback((t: Tender | null) => { shownSeq.current = ++loadSeq.current; setTenderState(t); }, []);
  const [docs, setDocs] = useState<DocumentMetadata[]>([]);
  const [jobs, setJobs] = useState<ProcessingStatus[]>([]);
  const [reqs, setReqs] = useState<ExtractedRequirement[]>([]);
  const [reviews, setReviews] = useState<Record<string, ReviewState>>({});
  const [coverage, setCoverage] = useState<Record<string, Coverage | null>>({});
  const [outline, setOutline] = useState<OutlineEntry[]>([]);
  const [docId, setDocId] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<ExtractedRequirement | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [docType, setDocType] = useState("auto");
  const [summaries, setSummaries] = useState<DocSummaryRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [conflicts, setConflicts] = useState<ConflictRecord[]>([]);
  const [checks, setChecks] = useState<{ checks: ConflictCheck[]; checked_at: string | null }>({ checks: [], checked_at: null });
  const [checklist, setChecklist] = useState<ChecklistItem[]>([]);
  const [amendments, setAmendments] = useState<Amendment[]>([]);
  const [supersedes, setSupersedes] = useState("");
  const [params, setParams] = useSearchParams();
  const [preset, setPreset] = useState<{ category: string; at: number } | null>(null);
  const [pinned, setPinned] = useState<EvidenceReference | null>(null);    // a conflict's source shown on its page
  const [trust, setTrust] = useState<Trust | null>(null);
  const [ourDocs, setOurDocs] = useState(0);
  const [asking, setAsking] = useState(false);
  const [searching, setSearching] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [jump, setJump] = useState<{ vid: string; page: number; bbox: number[] | null } | null>(null);   // a search hit or a cited quote
  const navigate = useNavigate();
  const tab = params.get("tab") ?? "";
  const setTab = useCallback((t: string) => setParams((p) => { p.set("tab", t); return p; }, { replace: true }), [setParams]);

  const load = useCallback(async () => {
    const seq = ++loadSeq.current;
    try {
      const [t, d, j, r, rv, cf, ck, cl, am, ds] = await Promise.all([api.tender(id), api.documents(id), api.jobs(id), api.requirements(id), api.reviews(id),
        api.conflicts(id), api.conflictChecks(id), api.checklist(id), api.amendments(id), api.documentSummaries(id).catch(() => [])]);
      api.trust(id).then(setTrust).catch(() => setTrust(null));
      api.tenderLibrary(id).then((x) => setOurDocs(x.length)).catch(() => undefined);
      if (seq < shownSeq.current) return;                  // an action or a newer load is already on screen
      shownSeq.current = seq;
      setTenderState(t); setDocs(d); setJobs(j); setReqs(r); setConflicts(cf); setChecks(ck); setChecklist(cl); setAmendments(am); setSummaries(ds);
      if (!new URLSearchParams(window.location.search).get("tab")) setTab("steps");
      setReviews(Object.fromEntries(rv.map((x) => [x.requirement_id, x])));
      const cov = await Promise.all(d.map((x) => api.coverage(x.document_version_id)));
      setCoverage(Object.fromEntries(d.map((x, i) => [x.document_version_id, cov[i]])));
      setDocId((cur) => cur ?? d.find((x) => x.doc_type === "rfp")?.document_version_id ?? d[0]?.document_version_id ?? null);
      // After a re-parse the selected item may be replaced; keep the selection on the item with the same attribute and quote.
      setSelected((cur) => cur ? r.find((x) => x.requirement_id === cur.requirement_id)
        ?? r.find((x) => x.attribute === cur.attribute && x.sources[0]?.quote === cur.sources[0]?.quote) ?? null : null);
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }, [id, setTab]);

  useEffect(() => { load(); }, [load]);
  // Links from the search palette: ?req=<id> opens that item, ?doc=<version>&page=<n> opens that page.
  useEffect(() => {
    const rid = params.get("req"), vid = params.get("doc");
    if (rid && reqs.length) {
      const r = reqs.find((x) => x.requirement_id === rid);
      if (r) open(r);
      setParams((p) => { p.delete("req"); return p; }, { replace: true });
    } else if (vid && docs.length) {
      setDocId(vid); setPage(Number(params.get("page")) || 1); setTab("documents");
      setParams((p) => { p.delete("doc"); p.delete("page"); return p; }, { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reqs.length, docs.length, params]);
  const active = jobs.some((j) => ["queued", "leased", "running"].includes(j.state));
  useEffect(() => {
    if (!active || MOCK) return;
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [active, load]);
  useEffect(() => { if (docId) api.outline(docId).then(setOutline); else setOutline([]); }, [docId, coverage]);
  const loadHistory = useCallback(async (rid: string | undefined) => setHistory(rid ? await api.history(rid).catch(() => []) : []), []);
  useEffect(() => { loadHistory(selected?.requirement_id); }, [selected?.requirement_id, loadHistory]);

  const names = useMemo(() => Object.fromEntries(docs.map((d) => [d.document_version_id, d.filename])), [docs]);
  const statusOf = useCallback((r: ExtractedRequirement) => reviews[r.requirement_id]?.review_status ?? r.review_status, [reviews]);

  async function onUpload(files: FileList | File[] | null, type: string = docType) {
    if (!files?.length) return;
    setError(null);
    try {
      // D-016: files go up side by side; each one is sorted and read on its own.
      await Promise.all(Array.from(files).map((f) => api.upload(id, f, type, supersedes || undefined)));
      setSupersedes("");
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? `${e.problem.title} (${e.problem.code})` : String(e));
    }
  }

  async function markAs(vid: string, t: string) {
    setError(null);
    try {
      await api.markAs(vid, t);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }

  // The model pass (P4-01, D-005): about 30 s per window with the local model on a laptop, seconds with an API
  // provider (D-016). It replaces the rule-only list of that document with the merged one; reviews carry over.
  async function checkWithModel(versionId: string) {
    setError(null);
    try {
      await api.startJob(id, "extract_requirements", [versionId]);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? `${e.problem.title} (${e.problem.code})` : String(e));
    }
  }

  function select(r: ExtractedRequirement) {
    if (selected?.requirement_id === r.requirement_id) return setSelected(null);
    open(r);
  }

  function open(r: ExtractedRequirement) {
    setPinned(null);
    setJump(null);
    setSelected(r);
    const src = r.sources[0];
    if (src) { setDocId(src.document_version_id); setPage(src.page); }
    setTab("documents");
  }

  function goTo(vid: string, pg: number, bbox: number[] | null = null) {
    setSelected(null);
    setPinned(null);
    setJump({ vid, page: pg, bbox });
    setDocId(vid);
    setPage(pg);
    setTab("documents");
  }

  async function reread(vid: string) {
    setError(null);
    try {
      await api.startJob(id, "parse_document", [vid]);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? `${e.problem.title} (${e.problem.code})` : String(e));
    }
  }

  async function trustAction(a: string) {
    const all = trust?.documents ?? [];
    if (a === "reread") {
      // Failed files first; otherwise files with unread pages, then corrigenda and pre-bid replies not read yet.
      const failed = all.filter((d) => d.state === "failed");
      const gaps = all.filter((d) => d.state === "read" && d.failed_pages.length);
      const changes = all.filter((d) => ["corrigendum", "prebid_reply"].includes(d.doc_type ?? "") && d.state !== "read" && d.state !== "reading");
      for (const d of failed.length ? failed : gaps.length ? gaps : changes) await reread(d.document_version_id);
    } else if (a === "ai") {
      // The model pass on every read document it has not finished yet; the card shows "running" until it is done.
      for (const d of all.filter((x) => x.state === "read" && !x.ai_checked)) await checkWithModel(d.document_version_id);
    } else setTab(a);
  }

  async function removeTender() {
    try {
      await api.deleteTender(id, tender!.title);
      navigate("/", { replace: true });
    } catch (e) {
      throw new Error(e instanceof ApiError ? e.problem.title : String(e));
    }
  }

  function showSource(s: EvidenceReference) {
    setSelected(null);
    setJump(null);
    setPinned(s);
    setDocId(s.document_version_id);
    setPage(s.page);
    setTab("documents");
  }

  async function resolve(cid: string, status: ConflictStatus, note: string) {
    await api.resolveConflict(cid, status, note);
    await load();
  }

  async function updateChecklist(itemId: string, patch: ChecklistPatch) {
    try {
      const n = await api.updateChecklistItem(itemId, patch);
      setChecklist((cur) => cur.map((c) => (c.checklist_item_id === itemId ? n : c)));
    } catch (e) {
      if (e instanceof ApiError && e.problem.status === 409) {     // someone else changed it, or a newer run replaced it
        setChecklist(await api.checklist(id));
        throw new Error(`${e.problem.title}. The list has been reloaded.`);
      }
      throw e instanceof ApiError ? new Error(e.problem.title) : e;
    }
  }

  async function acknowledge(aid: string, patch: AmendmentPatch) {
    try {
      const n = await api.acknowledgeAmendment(aid, patch);
      setAmendments((cur) => cur.map((a) => (a.amendment_id === aid ? n : a)));
      if (patch.apply_date) setTender(await api.tender(id));
    } catch (e) {
      if (e instanceof ApiError && e.problem.status === 409) {
        setAmendments(await api.amendments(id));
        throw new Error(`${e.problem.title}. The list has been reloaded.`);
      }
      throw e instanceof ApiError ? new Error(e.problem.title) : e;
    }
  }

  async function runCheck() {
    setError(null);
    try {
      await api.startJob(id, "reconcile_requirements", docs.map((d) => d.document_version_id));
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? `${e.problem.title} (${e.problem.code})` : String(e));
    }
  }

  async function archive(archived: boolean) {
    try {
      setTender(await api.archiveTender(id, archived));
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }

  if (!tender) return <p className="page-pad">{error ?? "Loading…"}</p>;
  const reviewed = reqs.filter((r) => statusOf(r) !== "pending").length;
  const src = selected?.sources[0] ?? pinned ?? (jump ? { document_version_id: jump.vid, page: jump.page, bbox: jump.bbox } : undefined);
  const doc = docs.find((d) => d.document_version_id === docId);
  // D-013: a closed tender is read-only; the hub refuses changes, so the screen does not offer them.
  const closed = ["won", "lost", "withdrawn", "cancelled", "no_go"].includes(tender.state);
  const canUpload = !closed && me.permissions.includes("document.upload");
  const canAnalyse = !closed && me.permissions.includes("analysis.start");
  const running = jobs.filter((j) => ["queued", "leased", "running"].includes(j.state));
  const modelJob = running.find((j) => j.stage === "model");
  const openConflicts = conflicts.filter((c) => c.status === "open").length;
  const checking = running.some((j) => j.stage === "compare" || j.stage === "read");
  const progress = checklistProgress(checklist);
  const openAmendments = amendments.filter((a) => a.status === "open").length;
  const amendedText = (r: ExtractedRequirement) => (r.amended_by ?? []).map((aid) => amendments.find((a) => a.amendment_id === aid)).filter(Boolean) as Amendment[];
  const modelDone = (vid: string) => reqs.some((r) => r.sources[0]?.document_version_id === vid && r.found_by?.includes("model"));

  return (
    <div className="ws">
      <header className="ws-head">
        <div className="ws-titles">
          <span className="eyebrow">{tender.portal === "gem" ? "GeM" : tender.portal === "buyer_site" ? "Buyer website" : "Other portal"}{tender.reference && <> · <span className="num">{tender.reference}</span></>}</span>
          <h1>{tender.title}</h1>
          <p className="ws-meta">{tender.buyer ?? "Buyer not stated"}</p>
          <div className="ws-chips">
            <span className={`chip ${STATE_TONE[tender.state] ?? ""}`}><span className={`state s-${tender.state}`}>{STATE_LABEL[tender.state] ?? tender.state}</span></span>
            {!closed && <Countdown at={tender.submission_at} />}
          </div>
        </div>
        <div className="ws-tools">
          <button className="tool-btn ask-btn" onClick={() => setAsking(true)} disabled={!docs.length}><span aria-hidden="true">✦</span> Ask AI</button>
          <button className="tool-btn" onClick={() => setSearching(true)} disabled={!docs.length}>
            <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M20 20l-3.5-3.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
            Search in documents</button>
        </div>
        <dl className="ws-dates">
          <div><dt>Pre-bid</dt><dd>{fmtDate(tender.prebid_at)}</dd></div>
          <div><dt>Submission</dt><dd>{fmtDate(tender.submission_at)}</dd></div>
          <div><dt>Opening</dt><dd>{fmtDate(tender.opening_at)}</dd></div>
        </dl>
      </header>
      {error && <p className="error banner" role="alert">{error}</p>}
      {closed && tab !== "decision" && <p className="banner archived-banner">This tender is closed ({STATE_LABEL[tender.state] ?? tender.state}). It is read-only.</p>}
      {tender.archived_at && (
        <p className="banner archived-banner">Archived {fmtDate(tender.archived_at)}. It is hidden from the tender list.
          {me.permissions.includes("tender.create") && <button className="quiet" onClick={() => archive(false)}>Restore</button>}</p>
      )}

      <BubbleNav className="ws-nav" label="Tender views" size="lg" active={tab} onSelect={setTab}
        items={[
          { key: "steps", label: "Steps" },
          { key: "overview", label: "Overview" },
          { key: "documents", label: "Requirements", badge: reqs.length ? reqs.length - reviewed : null, title: "Documents and requirements: each item on its page" },
          { key: "changes", label: "Changes", badge: openAmendments || null, hot: openAmendments > 0 },
          { key: "evidence", label: "Evidence", badge: ourDocs || null, title: "Company papers gathered for this bid" },
          { key: "compliance", label: "Compliance" },
          { key: "decision", label: "Decision" },
          { key: "checklist", label: "Checklist", badge: progress.total ? `${progress.done}/${progress.total}` : null },
        ]}
        more={[
          { key: "conflicts", label: "Conflicts", badge: openConflicts || null, hot: openConflicts > 0 },
          { key: "tasks", label: "Tasks" },
        ]}
        moreLabel={openConflicts ? `More · ${openConflicts} conflict${openConflicts === 1 ? "" : "s"}` : "More"}
        actions={[
          ...(!tender.archived_at && me.permissions.includes("tender.create")
            ? [{ key: "archive", label: "Archive tender", onClick: () => archive(true), title: "Hide it from the tender list. Nothing is deleted; it can be restored." }] : []),
          ...(me.permissions.includes("tender.delete")
            ? [{ key: "delete", label: "Delete tender…", danger: true, onClick: () => setDeleting(true), title: "Remove the tender, its files and everything found in them. Cannot be undone." }] : []),
        ]} />

      <div className="view" key={tab}>
      {tab === "steps" && (
        <GuidedPanel tender={tender} me={me} docs={docs} jobs={jobs} reqs={reqs} summaries={summaries} statusOf={statusOf}
          canUpload={canUpload} canAnalyse={canAnalyse} onUpload={(f, t) => onUpload(f, t)} onMarkAs={markAs} onCheck={checkWithModel}
          openChanges={openAmendments} totalChanges={amendments.length + docs.filter((d) => d.version_no > 1).length} openConflicts={openConflicts}
          checklist={progress} ourDocs={ourDocs} trust={trust} onReread={reread} onAsk={() => setAsking(true)}
          preparation={<>
            {me.permissions.includes("export.create") && <ComplianceExports tenderId={id} reviewedDefault />}
            <DecisionPanel tenderId={id} me={me} onTender={setTender} onGo={setTab} onItem={() => undefined} preparing />
          </>}
          onGo={(t) => setTab(t)} />
      )}

      {tab === "overview" && trust && <TrustCard trust={trust} onAction={trustAction} />}
      {tab === "overview" && (
        <TenderOverview reqs={reqs} conflicts={conflicts} checks={checks.checks} statusOf={statusOf} checklist={checklist}
          onChecklist={() => setTab("checklist")}
          docName={(v) => (v ? names[v] ?? "document" : "")} onItem={open}
          onCategory={(c) => { setPreset({ category: c, at: Date.now() }); setSelected(null); setTab("documents"); }}
          onConflicts={() => setTab("conflicts")} />
      )}

      {tab === "checklist" && (
        <ChecklistPanel items={checklist} docName={(v) => names[v] ?? "document"} canEdit={me.permissions.includes("checklist.update")}
          onShow={showSource} onUpdate={updateChecklist} />
      )}

      {tab === "conflicts" && (
        <ConflictsPanel conflicts={conflicts} checks={checks.checks} checkedAt={checks.checked_at} docName={(v) => names[v] ?? "document"}
          canResolve={me.permissions.includes("conflict.resolve")} canRun={canAnalyse && docs.length > 1} running={checking}
          onShow={showSource} onResolve={resolve} onRun={runCheck} />
      )}

      {tab === "decision" && (
        <DecisionPanel tenderId={id} me={me} onTender={setTender} onGo={setTab}
          onItem={(rid) => { const r = reqs.find((x) => x.requirement_id === rid); if (r) open(r); }} />
      )}

      {tab === "compliance" && (
        <CompliancePanel tenderId={id} me={me} reqs={reqs} docs={docs} jobs={jobs} readOnly={closed}
          linkedFiles={ourDocs} onEvidence={() => setTab("evidence")} onItem={open} onStarted={load} />
      )}

      {tab === "evidence" && <TenderLibraryPanel tenderId={id} canEdit={!closed && me.permissions.includes("company.manage")} onChanged={setOurDocs} />}

      {tab === "tasks" && <TasksPanel tenderId={id} me={me} reqs={reqs} checklist={checklist} />}

      {tab === "changes" && (
        <ChangesPanel amendments={amendments} reqs={reqs} docs={docs} docName={(v) => names[v] ?? "document"}
          canAck={me.permissions.includes("requirement.review")} onShow={showSource} onItem={open} onAck={acknowledge}
          loadChanges={api.versionChanges} />
      )}

      {tab === "documents" && <div className="ws-grid">
        <aside className="ws-left">
          <section className="panel">
            <h2>Documents</h2>
            {canUpload && (
              <div className="upload">
                <label className="field">
                  <span>Type</span>
                  <select value={docType} onChange={(e) => setDocType(e.target.value)} aria-label="Document type">
                    {DOC_TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                </label>
                {docs.length > 0 && (
                  <label className="field">
                    <span>Replaces</span>
                    <select value={supersedes} onChange={(e) => setSupersedes(e.target.value)} aria-label="New version of">
                      <option value="">Nothing: a new document</option>
                      {docs.map((d) => <option key={d.document_version_id} value={d.document_version_id}>New version of {d.filename} (v{d.version_no})</option>)}
                    </select>
                  </label>
                )}
                <label className="file-btn">
                  Add PDF, Word or Excel
                  <input type="file" accept=".pdf,.docx,.xlsx" multiple onChange={(e) => { onUpload(e.target.files); e.target.value = ""; }} aria-label="Upload documents" />
                </label>
              </div>
            )}
            <ul className="docs">
              {docs.map((d) => (
                <li key={d.document_version_id} className={d.document_version_id === docId ? "current" : ""}>
                  <button className="doc-btn" onClick={() => { setDocId(d.document_version_id); setPage(1); }}>
                    <span className="doc-name">{d.filename}</span>
                    <span className="doc-meta">{DOC_TYPES.find(([v]) => v === d.doc_type)?.[1] ?? d.doc_type} · v{d.version_no} · {(d.size_bytes / 1024).toFixed(0)} KB</span>
                  </button>
                  {coverage[d.document_version_id] === null && active ? <span className="quiet-text">Being read…</span> : <CoverageLine coverage={coverage[d.document_version_id]} />}
                  <JobTimes jobs={jobs} versionId={d.document_version_id} />
                  {canAnalyse && coverage[d.document_version_id] && (
                    modelDone(d.document_version_id)
                      ? <span className="quiet-text small">Checked with AI</span>
                      : <button className="quiet small-btn" disabled={active} onClick={() => checkWithModel(d.document_version_id)}
                          title="Reads every page again with the AI model chosen under Administration: seconds a window with an API, about 30 seconds with the local model">
                          Check with AI
                        </button>
                  )}
                </li>
              ))}
              {docs.length === 0 && <li className="quiet-text">No documents yet. Add the RFP, the GeM bid and any corrigenda.</li>}
            </ul>
            {modelJob ? (
              <p className="working">{modelJob.message ?? "The model is reading"}: <span className="num">{Math.round(modelJob.progress * 100)}%</span>
                {running.length > 1 && <>, then {running.length - 1} more job(s)</>}</p>
            ) : active && <p className="working">Reading {running.length} document(s)…</p>}
            {jobs.filter((j) => j.state === "failed").slice(-1).map((j) => (
              <p key={j.job_id} className="error">{j.job_type === "extract_requirements" ? "The AI check stopped" : "A document could not be read"}{j.message ? `: ${j.message}` : ". Upload it again or check the worker."}</p>
            ))}
          </section>
          {doc && (
            <section className="panel">
              <h2>Contents</h2>
              <Outline entries={outline} page={page} onGo={setPage} />
            </section>
          )}
        </aside>

        <main className="ws-centre">
          <DocumentViewer url={doc ? api.contentUrl(doc.document_version_id) : null} page={page} onPage={setPage} title={doc?.filename}
            highlight={src && src.document_version_id === docId ? { page: src.page, bbox: (src.bbox as Box | null) ?? null } : null} />
        </main>

        <aside className="ws-right">
          <section className="panel">
            <div className="req-summary">
              <h2>Requirements</h2>
              {reqs.length > 0 && (
                <p data-testid="review-progress"><strong className="num">{reviewed}</strong> of <span className="num">{reqs.length}</span> reviewed</p>
              )}
            </div>
            {reqs.length > 0 && <progress value={reviewed} max={reqs.length} aria-label="Review progress" />}
            <p className="quiet-text small">Found by reading every page, by fixed rules and, where a document was checked, the AI model. Each one is a candidate until a person reviews it.</p>
            <RequirementList items={reqs} statusOf={statusOf} docName={(v) => (v ? names[v] ?? "document" : "")}
              docOrder={docs.map((d) => d.document_version_id)} presetCategory={preset} selectedId={selected?.requirement_id ?? null}
              onSelect={select}
              renderSelected={(r) => (
                <>
                  {r.sources[0] ? (
                    <blockquote className="quote">
                      “{r.sources[0].quote}”
                      <footer>{verificationLabel(r.sources[0].verification)} · confidence <span className="num">{Math.round(r.confidence * 100)}%</span></footer>
                    </blockquote>
                  ) : r.modality === "not_stated" ? (
                    <p className="quiet-text">The document does not state this. Nothing was assumed; check the tender yourself before relying on it.</p>
                  ) : (
                    <p className="error">This item has no source. It must not be relied on.</p>
                  )}
                  {amendedText(r).map((a) => (
                    <p key={a.amendment_id} className="amended-note">
                      <strong>Changed by a corrigendum:</strong> “{a.amended_text.length > 300 ? `${a.amended_text.slice(0, 300)}…` : a.amended_text}”
                      <button className="linklike" onClick={() => setTab("changes")}>See the amendment</button>
                    </p>
                  ))}
                  <ItemFacts r={r} />
                  <ReviewPanel item={r} state={reviews[r.requirement_id]} history={history} canReview={me.permissions.includes("requirement.review")}
                    submit={api.submitReview} onChanged={async () => { await load(); await loadHistory(r.requirement_id); }} />
                </>
              )} />
          </section>
        </aside>
      </div>}
      </div>
      <AskPanel tenderId={id} open={asking} onClose={() => setAsking(false)} name={me.display_name}
        onSource={(c: Citation) => { setAsking(false); goTo(c.document_version_id, c.page, c.bbox ?? null); }} />
      <DocSearch tenderId={id} open={searching} onClose={() => setSearching(false)}
        onOpen={(h: DocHit) => { setSearching(false); goTo(h.document_version_id, h.page, h.bbox); }} />
      <ConfirmDialog open={deleting} title="Delete this tender for good?" word={tender.title} action="Delete tender"
        onCancel={() => setDeleting(false)} onConfirm={removeTender}
        body={<p>This removes the tender, its <strong className="num">{docs.length}</strong> file(s), the <strong className="num">{reqs.length.toLocaleString("en-IN")}</strong> requirement(s)
          found in them, reviews, checklist, tasks and questions. It cannot be undone. The audit log keeps a record that it was deleted, and by whom.
          Company papers in the library stay.</p>} />
    </div>
  );
}

const OP: Record<string, string> = { gte: "at least", gt: "more than", lte: "at most", lt: "less than", eq: "exactly", between: "between", exists: "must exist" };

// What the model added to an item. Numbers were checked against the quote; the rest is the model's reading,
// which is why the item still needs review.
function ItemFacts({ r }: { r: ExtractedRequirement }) {
  const n = r.normalized;
  if (!n && !r.disqualifying && !r.proof_required?.length) return null;
  return (
    <dl className="facts">
      {n && n.operator !== "text" && (
        <div><dt>Threshold</dt><dd><span className="num">{OP[n.operator] ?? n.operator} {String(n.value ?? "")}{n.value_max != null ? ` and ${String(n.value_max)}` : ""}</span> {n.unit ?? ""}</dd></div>
      )}
      {r.disqualifying && <div><dt>If not met</dt><dd className="mod-mandatory">The bid may be rejected</dd></div>}
      {!!r.proof_required?.length && <div><dt>Proof to attach</dt><dd>{r.proof_required.join("; ")}</dd></div>}
    </dl>
  );
}
