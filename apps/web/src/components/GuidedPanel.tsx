// D-016, redesigned 4 Dec 2026, D-018 the same day: the guided path through one tender, one step on screen at a time,
// in the order bid teams work (intake, read, check, changes, evidence, decide, prepare; see TASK_STATUS for sources).
// 1 add documents, 2 read and sort (automatic), 3 check the results, 4 changes and conflicts, 5 our evidence,
// 6 go / no-go, 7 prepare the bid. The step reached is worked out from the data, so a person can leave and come back.
// They can look back at any step already reached; when the next one becomes ready, a bar offers it rather than
// jumping there while they read. Each file gets a card: its type (by rules; a person can change it), the facts read
// from it by code with their page, and a short AI summary labelled as such, folded to two lines until asked for.
import { CSSProperties, DragEvent, type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { api, type Me } from "../api";
import type { DocSummaryRow, Eligibility, Trust } from "../api/client";
import type { DocumentMetadata, ExtractedRequirement, ProcessingStatus, Tender } from "../contracts/generated";
import { CountUp } from "./motion";
import { TrustCard } from "./TrustCard";

export const DOC_TYPE_LABEL: Record<string, string> = {
  rfp: "RFP", bid_document: "GeM bid document", corrigendum: "Corrigendum or addendum", prebid_reply: "Pre-bid replies",
  annexure: "Annexure", commercial_template: "Commercial template", oem_confirmation: "OEM confirmation", other: "Other",
  product_document: "Product document", company_document: "Company document",
};
const MARKABLE = ["rfp", "bid_document", "corrigendum", "prebid_reply", "annexure", "commercial_template", "oem_confirmation", "other"];
const LIVE = ["queued", "leased", "running"];
const STEPS = ["Add documents", "Read and sort", "Check results", "Changes", "Our evidence", "Go / no-go", "Prepare bid"];
const N = STEPS.length;
const PREPARE = ["in_preparation", "final_review", "ready_to_submit", "submitted", "won", "lost"];
const READY_NOTE: Record<number, string> = {
  3: "Every page is read. Check the results next.",
  4: "Every requirement is reviewed. Next, the changes the corrigenda and pre-bid replies make.",
  5: "Changes and conflicts are settled. Next, match the tender against our records.",
  6: "Open the go/no-go brief to see the decision and any remaining gaps.",
  7: "Decided. Prepare the bid.",
};

type Props = {
  tender: Tender; me: Me; docs: DocumentMetadata[]; jobs: ProcessingStatus[]; reqs: ExtractedRequirement[]; summaries: DocSummaryRow[];
  statusOf: (r: ExtractedRequirement) => string; canUpload: boolean; canAnalyse: boolean;
  openChanges: number; totalChanges: number; openConflicts: number; checklist: { done: number; total: number }; ourDocs: number;
  trust: Trust | null;
  preparation: ReactNode;
  onUpload: (files: FileList | File[], docType: string) => Promise<void>; onMarkAs: (vid: string, docType: string) => Promise<void>;
  onCheck: (vid: string) => Promise<void>; onReread: (vid: string) => Promise<void>; onGo: (tab: string) => void; onAsk: () => void;
};

function latest(jobs: ProcessingStatus[], vid: string, type: string) {
  return jobs.filter((j) => j.job_type === type && j.document_version_ids?.includes(vid))
    .sort((a, b) => Date.parse(a.created_at ?? "") - Date.parse(b.created_at ?? "")).at(-1);
}

function stateText(j: ProcessingStatus | undefined, doing: string, done: string) {
  if (!j) return null;
  if (j.state === "queued" || j.state === "leased") return { text: `${doing}: waiting for the worker`, live: true };
  if (j.state === "running") return { text: `${doing}${j.message ? `: ${j.message}` : `: ${Math.round(j.progress * 100)}%`}`, live: true, progress: j.progress };
  if (j.state === "failed") return { text: `${doing} failed${j.message ? `: ${j.message}` : ""}`, failed: true };
  if (j.state === "succeeded") return { text: done };
  return null;
}

export function GuidedPanel(p: Props) {
  const [elig, setElig] = useState<Eligibility | null>(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const byVid = useMemo(() => Object.fromEntries(p.summaries.map((s) => [s.document_version_id, s])), [p.summaries]);
  const parsed = (vid: string) => latest(p.jobs, vid, "parse_document")?.state === "succeeded";
  const modelDone = (vid: string) => latest(p.jobs, vid, "extract_requirements")?.state === "succeeded"
    || p.reqs.some((r) => r.sources[0]?.document_version_id === vid && r.found_by?.includes("model"));
  const anyLive = p.jobs.some((j) => LIVE.includes(j.state));
  const pdfs = p.docs.filter((d) => d.mime_type === "application/pdf");
  const allRead = pdfs.length > 0 && pdfs.every((d) => parsed(d.document_version_id));
  const failed = pdfs.filter((d) => latest(p.jobs, d.document_version_id, "parse_document")?.state === "failed");
  const reviewed = p.reqs.filter((r) => p.statusOf(r) !== "pending").length;
  const mandatory = p.reqs.filter((r) => r.modality === "mandatory").length;
  const disq = p.reqs.filter((r) => r.disqualifying).length;
  const checked = pdfs.filter((d) => modelDone(d.document_version_id)).length;
  useEffect(() => { if (allRead) api.eligibility(p.tender.tender_id).then(setElig).catch(() => setElig(null)); }, [allRead, p.tender.tender_id, p.reqs.length]);

  const preparing = PREPARE.includes(p.tender.state);
  const decided = preparing || p.tender.state === "no_go";
  const step = preparing ? 7 : decided || p.tender.state === "go_no_go_pending" ? 6
    : !p.docs.length ? 1 : !allRead ? 2 : reviewed < p.reqs.length || !p.reqs.length ? 3
    : p.openChanges + p.openConflicts > 0 ? 4 : 5;
  const reached = preparing ? 7 : allRead || step >= 6 ? 6 : Math.max(step, p.docs.length ? 2 : 1);
  const [view, setView] = useState(step);
  const [dir, setDir] = useState<"fwd" | "back">("fwd");
  const top = useRef<HTMLDivElement>(null);
  function go(n: number) {
    setDir(n >= view ? "fwd" : "back");
    setView(n);
    top.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  }

  async function drop(files: FileList | File[]) {
    if (!files.length) return;
    setBusy(true);
    try { await p.onUpload(files, "auto"); go(2); } finally { setBusy(false); }
  }
  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    if (p.canUpload) drop(e.dataTransfer.files);
  }

  const dropzone = p.canUpload && (
    <label className={`dropzone${p.docs.length ? " compact" : ""}${dragging ? " over" : ""}`} onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)} onDrop={onDrop}>
      <span className="drop-ico" aria-hidden="true">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 16V4" /><path d="m6 10 6-6 6 6" /><path d="M4 20h16" /></svg>
      </span>
      <strong>{busy ? "Uploading…" : p.docs.length ? "Add more files" : "Drop the tender's files here"}</strong>
      <span className="quiet-text small">{p.docs.length ? "Corrigenda, annexures or a new version" : "or click to choose · PDF, Word or Excel · the type is detected for you"}</span>
      <input type="file" accept=".pdf,.docx,.xlsx" multiple disabled={busy} onChange={(e) => { if (e.target.files) drop(e.target.files); e.target.value = ""; }}
        aria-label="Upload tender documents" />
    </label>
  );

  const next = (n: number, label: string, enabled: boolean, waiting?: string) => (
    <div className="right">
      {!enabled && waiting && <span className="quiet-text small">{waiting}</span>}
      <button className="primary next-btn" disabled={!enabled} onClick={() => go(n)}>{label} <span className="arrow" aria-hidden="true">→</span></button>
    </div>
  );
  const back = view > 1 ? <button className="quiet" onClick={() => go(view - 1)}>← Back</button> : <span />;
  const H = (n: number, title: string, lede: string) => view === n && <><h2 id={`step-${n}`}>{title}</h2><p className="step-lede">{lede}</p></>;

  return (
    <div className="wizard" ref={top}>
      <div className="rail-wrap">
      <span className="rail-track" aria-hidden="true"><span className="rail-fill" style={{ width: `${(view - 1) * (100 / (N - 1))}%` }} /></span>
      <ol className="rail" aria-label="Steps" style={{ "--n": N } as CSSProperties}>
        {STEPS.map((t, i) => {
          const n = i + 1, done = n === 1 ? !!p.docs.length : n === 2 ? allRead : n === 3 ? !!p.reqs.length && reviewed === p.reqs.length
            : n === 4 ? allRead && p.openChanges + p.openConflicts === 0 : n === 6 && decided;
          return (
            <li key={t} className={`${done ? "done" : n === step ? "now" : ""}${n === view ? " viewing" : ""}`} aria-current={n === view ? "step" : undefined}>
              <button className="rail-node num" disabled={n > reached} onClick={() => go(n)} aria-label={`Step ${n}: ${t}${done ? ", done" : n === view ? ", current" : ""}`}>
                {done ? "✓" : n}
              </button>
              <span className="rail-label">{t}</span>
            </li>
          );
        })}
      </ol>
      </div>

      {step > view && READY_NOTE[step] && (
        <div className="nudge" role="status">
          <span>{READY_NOTE[step]}</span>
          <button onClick={() => go(step)}>Go to step {step} →</button>
        </div>
      )}

      <section key={view} className={`step-card ${dir}`} aria-labelledby={`step-${view}`}>
        <header className="step-head">
          <span className="eyebrow">Step {view} of {N}</span>
          {H(1, "Add the tender's documents", "Drop everything in at once: the GeM bid, the RFP, corrigenda, pre-bid replies and annexures. Each file is sorted for you.")}
          {H(2, "Read and sort", "Nothing to do here unless a file fails. Each file is sorted in seconds, then every page is read.")}
          {H(3, "Check the results", "What was found, how far it can be trusted, and what still needs a person.")}
          {H(4, "Changes and conflicts", "Corrigenda and pre-bid replies change the RFP. See every change beside the item it touches.")}
          {H(5, "Our evidence", "Check that the company files are searchable, then map them against the tender requirements.")}
          {H(6, "Go / no-go", "Deadlines, blockers and gaps on one page. A manager decides, with a reason.")}
          {H(7, "Prepare the bid", "Finish the checklist, export the reviewed compliance sheet, and send the bid for final review.")}
        </header>

        {view === 1 && <>
          {dropzone}
          {p.docs.length > 0 && (
            <div className="facts-chips" aria-label="Files added">
              {p.docs.map((d, i) => <span key={d.document_version_id} className="fact-chip" style={{ "--d": `${i * 40}ms` } as CSSProperties}>
                <small>{DOC_TYPE_LABEL[d.doc_type] ?? d.doc_type}</small>{d.filename}</span>)}
            </div>
          )}
          <footer className="step-foot">{back}{next(2, "Read and sort", p.docs.length > 0, "Add at least one file")}</footer>
        </>}

        {view === 2 && <>
          {failed.length > 0 && (
            <div className="alert alert-stop" role="alert">
              <strong>{failed.length === 1 ? "One file could not be read" : `${failed.length} files could not be read`}.</strong>
              <span>Nothing from {failed.length === 1 ? "it" : "them"} is in the results yet. This happens when the laptop sleeps during a long read.</span>
              {p.canAnalyse && <button className="primary" onClick={() => failed.forEach((d) => p.onReread(d.document_version_id))}>Read again</button>}
            </div>
          )}
          <ul className="file-cards">
            {p.docs.map((d, i) => <FileCard key={d.document_version_id} i={i} d={d} row={byVid[d.document_version_id]} jobs={p.jobs} canEdit={p.canUpload}
              canRead={p.canAnalyse} onMarkAs={p.onMarkAs} onReread={p.onReread} />)}
          </ul>
          {dropzone}
          <footer className="step-foot">{back}{next(3, "Check results", allRead, anyLive ? "Still reading…" : failed.length ? "Read the failed file again first" : undefined)}</footer>
        </>}

        {view === 3 && <>
          {p.trust && <TrustCard trust={p.trust} compact onAction={(a) => a === "reread" ? failed.forEach((d) => p.onReread(d.document_version_id)) : p.onGo(a)} />}
          {p.reqs.length > 0 && (
            <div className="g-stats">
              <div><span className="g-big"><CountUp value={p.reqs.length} /></span><span>found</span></div>
              <div><span className="g-big"><CountUp value={mandatory} /></span><span>mandatory</span></div>
              <div className={disq ? "stop" : ""}><span className="g-big"><CountUp value={disq} /></span><span>may reject the bid</span></div>
              <div className={reviewed === p.reqs.length ? "ok-tone" : ""}><span className="g-big"><CountUp value={reviewed} /></span><span>reviewed by a person</span></div>
            </div>
          )}
          <div className="g-actions">
            <button className="primary" onClick={() => p.onGo("documents")} disabled={!p.reqs.length}>Review requirements</button>
            <button onClick={p.onAsk}><span aria-hidden="true">✦</span> Ask about this tender</button>
          </div>
          {p.reqs.length > 0 && (
            <details className="disclose" open={p.jobs.some((j) => j.job_type === "extract_requirements" && LIVE.includes(j.state)) || undefined}>
              <summary>AI double-check{checked > 0 ? ` · ${checked} of ${pdfs.length} done` : " · recommended"}</summary>
              <p className="quiet-text small">A second reading of every page for anything the rules missed. An AI find is kept only if its quote is on the page.</p>
              <ul className="g-docs">
                {pdfs.map((d) => {
                  const j = latest(p.jobs, d.document_version_id, "extract_requirements");
                  const st = stateText(j, "AI check", "AI check done");
                  return (
                    <li key={d.document_version_id}>
                      <span className="doc-name">{d.filename}</span>
                      {st ? <span className={st.failed ? "error small" : st.live ? "working small" : "ok small"}>{st.text}</span>
                        : parsed(d.document_version_id) && p.canAnalyse
                          ? <button className="small-btn" disabled={anyLive && !!j} onClick={() => p.onCheck(d.document_version_id)}>Check with AI</button>
                          : <span className="quiet-text small">{parsed(d.document_version_id) ? "Read by rules" : "Being read…"}</span>}
                      {st?.progress !== undefined && <span className="live-bar"><span style={{ width: `${Math.max(4, st.progress * 100)}%` }} /></span>}
                    </li>
                  );
                })}
              </ul>
            </details>
          )}
          <footer className="step-foot">{back}{next(4, "Changes", allRead, "Available once every document is read")}</footer>
        </>}

        {view === 4 && <>
          <div className="g-stats">
            <div className={p.openChanges ? "review-tone" : "ok-tone"}><span className="g-big"><CountUp value={p.totalChanges} /></span><span>changes found in corrigenda and pre-bid replies</span></div>
            <div className={p.openChanges ? "review-tone" : ""}><span className="g-big"><CountUp value={p.openChanges} /></span><span>still to acknowledge</span></div>
            <div className={p.openConflicts ? "stop" : "ok-tone"}><span className="g-big"><CountUp value={p.openConflicts} /></span><span>places the documents disagree</span></div>
          </div>
          {p.totalChanges === 0 && !p.docs.some((d) => d.doc_type === "corrigendum" || d.doc_type === "prebid_reply") && (
            <p className="quiet-text">No corrigendum or pre-bid replies added. If the buyer has published any, add them in step 1.</p>
          )}
          <div className="g-actions">
            <button className="primary" onClick={() => p.onGo("changes")} disabled={!p.totalChanges}>See the changes</button>
            <button onClick={() => p.onGo("conflicts")}>Conflicts</button>
          </div>
          <footer className="step-foot">{back}{next(5, "Our evidence", allRead)}</footer>
        </>}

        {view === 5 && <>
          {elig ? (
            <div className="g-stats">
              <div className="ok-tone"><span className="g-big"><CountUp value={elig.counts.met ?? 0} /></span><span>criteria met by our records</span></div>
              <div className={elig.counts.not_met ? "stop" : ""}><span className="g-big"><CountUp value={elig.counts.not_met ?? 0} /></span><span>not met</span></div>
              <div><span className="g-big"><CountUp value={elig.counts.data_not_found ?? 0} /></span><span>no company record yet</span></div>
              <div><span className="g-big"><CountUp value={p.ourDocs} /></span><span>company files gathered</span></div>
            </div>
          ) : <p className="quiet-text">Available once every document has been read.</p>}
          <div className="g-actions">
            <button className="primary" onClick={() => p.onGo("evidence")}>Manage evidence</button>
            <button onClick={() => p.onGo("compliance")} disabled={!allRead}>Map compliance</button>
          </div>
          <footer className="step-foot">{back}{next(6, "Go / no-go", allRead)}</footer>
        </>}

        {view === 6 && <>
          {decided ? (
            <div className="done-card"><span className="done-mark" aria-hidden="true">✓</span><h3>{preparing ? "Go decision recorded" : "No-go decision recorded"}</h3>
              <button onClick={() => p.onGo("decision")}>See the decision</button></div>
          ) : (
            <div className="g-actions"><button className="primary" onClick={() => p.onGo("decision")} disabled={!allRead}>Open the go/no-go brief</button></div>
          )}
          <footer className="step-foot">{back}{next(7, "Prepare bid", preparing,
            p.tender.state === "no_go" ? "Preparation stays closed after a no-go." : "Available after a manager records a go.")}</footer>
        </>}

        {view === 7 && <>
          <div className="g-stats">
            <div className={p.checklist.total && p.checklist.done === p.checklist.total ? "ok-tone" : ""}><span className="g-big"><CountUp value={p.checklist.done} /></span>
              <span>of {p.checklist.total} checklist items done</span></div>
          </div>
          <div className="g-actions">
            <button className="primary" onClick={() => p.onGo("checklist")}>Bid checklist</button>
            <button onClick={() => p.onGo("tasks")}>Tasks</button>
            <button onClick={() => p.onGo("compliance")}>Compliance sheet</button>
          </div>
          {p.preparation}
          <footer className="step-foot">{back}<span /></footer>
        </>}
      </section>
    </div>
  );
}

function FileCard({ d, i, row, jobs, canEdit, canRead, onMarkAs, onReread }: { d: DocumentMetadata; i: number; row?: DocSummaryRow; jobs: ProcessingStatus[];
  canEdit: boolean; canRead: boolean; onMarkAs: (vid: string, docType: string) => Promise<void>; onReread: (vid: string) => Promise<void> }) {
  const vid = d.document_version_id;
  const tri = latest(jobs, vid, "triage_document");
  const parse = latest(jobs, vid, "parse_document");
  const s = row?.summary;
  const sorting = tri && LIVE.includes(tri.state);
  const read = stateText(parse, "Reading", "Every page read");
  const typeSource = row?.type_source ?? "user";
  const [full, setFull] = useState(false);
  const [allFacts, setAllFacts] = useState(false);
  const ext = (d.filename.split(".").pop() ?? "").toUpperCase().slice(0, 4);
  const facts = (s?.facts ?? []).filter((f) => f.field !== "title");
  const pill = (j: ProcessingStatus | undefined) => (j ? (j.state === "succeeded" ? "done" : j.state === "failed" ? "failed" : "live") : "");
  return (
    <li className="file-card rise" style={{ "--d": `${i * 70}ms` } as CSSProperties}>
      <div className="fc-head">
        <span className={`fc-ico${ext === "PDF" ? " pdf" : ""}`} aria-hidden="true">{ext || "FILE"}</span>
        <div style={{ minWidth: 0 }}>
          <span className="doc-name">{d.filename}</span>
          <span className="doc-meta">v{d.version_no} · {(d.size_bytes / 1024).toFixed(0)} KB{s ? ` · ${s.pages_total} page${s.pages_total === 1 ? "" : "s"}` : ""}</span>
        </div>
        <div className="fc-type">
          {sorting || typeSource === "pending" ? <span className="chip chip-review"><span className="chip-dot" />{sorting ? "Sorting…" : "Type not decided"}</span> : (
            <span key={d.doc_type} className={`type-chip t-${typeSource}`} title={typeSource === "detected" ? s?.type_reason ?? "" : "Set by a person"}>
              {DOC_TYPE_LABEL[d.doc_type] ?? d.doc_type}
              <span className="type-how">{typeSource === "detected" ? (s?.type_basis === "model" ? "suggested by AI" : "detected") : typeSource === "user" ? "set by you" : ""}</span>
            </span>
          )}
          {canEdit && (
            <select className="mark-as" value="" onChange={(e) => e.target.value && onMarkAs(vid, e.target.value)} aria-label={`Mark ${d.filename} as`}>
              <option value="">Change type</option>
              {MARKABLE.map((t) => <option key={t} value={t}>{DOC_TYPE_LABEL[t]}</option>)}
            </select>
          )}
        </div>
      </div>
      <div className="fc-track">
        {(tri || d.mime_type === "application/pdf") && (
          <span className={`fc-pill ${pill(tri)}`}>{pill(tri) === "live" ? <span className="chip-dot" /> : pill(tri) === "done" ? "✓" : "○"} Sorted</span>
        )}
        <span className={`fc-pill ${pill(parse)}`}>{pill(parse) === "live" ? <span className="chip-dot" /> : pill(parse) === "done" ? "✓" : pill(parse) === "failed" ? "✕" : "○"}
          {" "}{read ? (read.live ? "Reading" : read.failed ? "Reading failed" : "Every page read") : d.mime_type === "application/pdf" ? "Waiting to be read" : "Kept, not read yet"}</span>
        {read?.live && <span className="live-bar" role="progressbar" aria-label="Reading progress" aria-valuenow={Math.round((read.progress ?? 0) * 100)}>
          <span style={{ width: `${Math.max(6, (read.progress ?? 0) * 100)}%` }} /></span>}
        {(read?.live || read?.failed) && read.text.includes(": ") && <span className="fc-live-msg">{read.text.split(": ").slice(1).join(": ")}</span>}
        {read?.failed && canRead && <button className="small-btn" onClick={() => onReread(vid)}>Read again</button>}
      </div>
      {facts.length > 0 && (
        <div className="facts-chips" aria-label="Facts read from this file">
          {(allFacts ? facts : facts.slice(0, 4)).map((f, k) => (
            <span key={f.field} className="fact-chip" title={`“${f.quote}”`} style={{ "--d": `${k * 40}ms` } as CSSProperties}>
              <small>{f.label}</small><span><span className="num">{f.value}</span><span className="pg">p. {f.page}</span></span>
            </span>
          ))}
          {facts.length > 4 && <button className="quiet small more-chip" onClick={() => setAllFacts((v) => !v)}>{allFacts ? "Fewer" : `+${facts.length - 4} more`}</button>}
        </div>
      )}
      {s?.ai_summary && (
        <div className="ai-summary" role="note">
          <span className="ai-label"><span className="spark" aria-hidden="true">✦</span>AI summary · {s.ai_summary.model}</span>
          <p className={`ai-text${full ? "" : " clamp"}`}>{s.ai_summary.text}</p>
          {full && s.ai_summary.key_points.length > 0 && <ul>{s.ai_summary.key_points.map((k, n) => <li key={n}>{k}</li>)}</ul>}
          <div className="row">
            <button className="linklike small" onClick={() => setFull((v) => !v)} aria-expanded={full}>{full ? "Show less" : "Read more"}</button>
            <span className="ai-foot">For orientation only, not used for any decision</span>
          </div>
        </div>
      )}
      {!s?.ai_summary && s?.ai_note && <p className="quiet-text small">{s.ai_note}</p>}
    </li>
  );
}
