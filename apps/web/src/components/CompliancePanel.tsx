// Compliance (P5, D-012, FR-14 to FR-16, FR-29, FR-30, FR-37). Map the tender's technical requirements against a
// product's or the company's documents, then review each proposed status with its quote. Compliant always shows a
// quote found on the document page. Selected rows can be sent for OEM sign-off and confirmed with the OEM's reply.
// The scoring calculator works only from a reviewed scoring rule; exports carry warnings for weak remarks.
// D-018: status tiles that filter, a search box, cards instead of a wide table, a selection bar, the calculator folded away.
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError, type Me } from "../api";
import type { ComplianceReview, ComplianceStatus, ExportKind, Product, ScoreBidder, ScoreResult } from "../api/client";
import type { ComplianceResult, DocumentMetadata, ExtractedRequirement, ProcessingStatus } from "../contracts/generated";
import { Chips, SearchBox, Segmented, Switch } from "./ui";

const STATUS: Record<string, string> = { compliant: "Complied", partially_compliant: "Partly complied", non_compliant: "Not complied",
  insufficient_evidence: "Evidence unconfirmed", not_applicable: "Not applicable" };
const REVIEW: Record<string, string> = { pending: "Not reviewed", approved: "Approved", corrected: "Corrected", rejected: "Rejected" };
const OEM: Record<string, string> = { none: "", pending: "OEM sign-off requested", confirmed: "OEM confirmed" };

type Props = { tenderId: string; me: Me; reqs: ExtractedRequirement[]; docs: DocumentMetadata[]; jobs: ProcessingStatus[];
  readOnly: boolean; linkedFiles: number; onEvidence: () => void;
  onItem: (r: ExtractedRequirement) => void; onStarted: () => void };

const STATUS_TONE: Record<string, string> = { compliant: "ok", partially_compliant: "warn", non_compliant: "stop", insufficient_evidence: "warn", not_applicable: "quiet" };
const PAGE = 40;
const BID_CATEGORIES = ["eligibility", "proof", "emd", "legal", "submission", "commercial"];
const ACTIVE = ["queued", "leased", "running"];

export function CompliancePanel({ tenderId, me, reqs, docs, jobs, readOnly, linkedFiles, onEvidence, onItem, onStarted }: Props) {
  const [allResults, setResults] = useState<ComplianceResult[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [subject, setSubject] = useState("company");
  const [scope, setScope] = useState<"technical" | "bid">("technical");
  const [selected, setSelected] = useState<string[]>([]);
  const [starting, setStarting] = useState(false);
  const [submitted, setSubmitted] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string[]>([]);
  const [review, setReview] = useState<"all" | "pending" | "done">("all");
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(PAGE);
  const byReq = useMemo(() => Object.fromEntries(reqs.map((r) => [r.requirement_id, r])), [reqs]);
  const latest = jobs.filter((j) => j.job_type === "map_compliance").at(-1);
  const mapping = !!latest && ACTIVE.includes(latest.state);
  const waiting = starting || (!!submitted && !jobs.some((j) => j.job_id === submitted));
  const results = useMemo(() => allResults.filter((r) => !r.stale && (subject === "company"
    ? r.subject.type === "company" : r.subject.id === subject)), [allResults, subject]);
  const load = useCallback(async () => {
    try {
      const [r, p] = await Promise.all([api.complianceResults(tenderId), api.products()]);
      setResults(r);
      setProducts(p);
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    } finally {
      setLoading(false);
    }
  }, [tenderId]);
  const finishedRun = latest && !mapping ? latest.job_id + latest.state : null;
  useEffect(() => { load(); }, [load, finishedRun]);
  useEffect(() => { setLimit(PAGE); }, [status, review, q, subject]);
  useEffect(() => { if (submitted && jobs.some((j) => j.job_id === submitted)) setSubmitted(null); }, [jobs, submitted]);
  useEffect(() => {
    if (!submitted) return;
    const timer = setInterval(onStarted, 3000);
    return () => clearInterval(timer);
  }, [submitted, onStarted]);

  async function start() {
    setError(null);
    setStarting(true);
    try {
      const job = await api.startMapping(tenderId, subject === "company" ? "company" : "product", subject === "company" ? undefined : subject,
        subject === "company" && scope === "bid" ? BID_CATEGORIES : undefined);
      setSubmitted(job.job_id);
      onStarted();
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    } finally {
      setStarting(false);
    }
  }
  async function oem(action: "request" | "confirm", doc?: string) {
    try {
      await api.oem(selected, action, doc);
      setSelected([]);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }
  const shownStatus = (r: ComplianceResult) => r.reviewed_value?.status ?? r.status;
  const counts = results.reduce<Record<string, number>>((a, r) => ({ ...a, [shownStatus(r)]: (a[shownStatus(r)] ?? 0) + 1 }), {});
  const pending = results.filter((r) => r.review_status === "pending").length;
  const oemDocs = docs.filter((d) => d.doc_type === "oem_confirmation");
  const canReview = !readOnly && me.permissions.includes("compliance.review");
  const list = useMemo(() => {
    const t = q.trim().toLowerCase();
    return results.filter((r) => (!status.length || status.includes(shownStatus(r)))
      && (review === "all" || (review === "pending") === (r.review_status === "pending"))
      && (!t || `${byReq[r.requirement_id]?.text ?? ""} ${r.remark_draft ?? ""} ${r.evidence[0]?.quote ?? ""}`.toLowerCase().includes(t)));
  }, [results, status, review, q, byReq]);

  return (
    <div className="compliance">
      <header className="panel-head">
        <div>
          <h2>Compliance against our documents</h2>
          <p className="quiet-text small">Compare requirements with our papers and review the proposed matches against their source pages.</p>
        </div>
      </header>
      {!readOnly && me.permissions.includes("analysis.start") && (
        <div className="map-card">
          <div className="grow">
            <span className="eyebrow">Check against</span>
            <Chips label="Check against" single value={[subject]} onChange={(v) => { setSubject(v[0] ?? "company"); setSelected([]); }}
              items={[{ value: "company", label: "Company papers" }, ...products.map((p) => ({ value: p.product_id, label: `${p.name}${p.model ? ` ${p.model}` : ""}` }))]} />
            {subject === "company" && <>
              <Segmented label="Mapping scope" value={scope} onChange={setScope} options={[
                { value: "technical", label: "Technical and scope" }, { value: "bid", label: "Eligibility and bid documents" },
              ]} />
              <p className="quiet-text small">{linkedFiles ? `Uses the ${linkedFiles} company files linked under Evidence.` : "Uses the company library until files are linked under Evidence."}</p>
            </>}
          </div>
          <button className="primary" disabled={waiting || mapping} onClick={start}>
            {waiting || mapping ? "Mapping…" : latest?.state === "failed" ? "Retry mapping" : results.length ? "Map again" : "Map compliance"}
          </button>
        </div>
      )}
      {(waiting || latest) && <section className="checks" aria-label="Mapping status">
        {waiting || latest?.state === "queued" || latest?.state === "leased" ? <p role="status">
          Mapping queued. {latest?.state === "leased" ? "The worker is opening the evidence." : "Waiting for the document worker. If this persists, check that the ClearBid worker is running."}
        </p> : latest?.state === "running" ? <>
          <p role="status">{latest.message ?? "Reading evidence and checking requirements…"} Results are saved when the run finishes.</p>
          <progress aria-label="Compliance mapping progress" value={latest.progress} max={1} /> <span className="num">{Math.round(latest.progress * 100)}%</span>
        </> : latest?.state === "failed" ? <p role="alert" className="error">
          Mapping failed. {latest.message?.includes("413") ? "The previous run hit a checkpoint size limit. Use Retry mapping." : latest.message ?? "Use Retry mapping to run it again."}
        </p> : latest?.state === "succeeded" ? <p role="status" className="calm">
          Mapping complete. {latest.message ?? "Review the results and their evidence below."}
        </p> : null}
      </section>}
      {error && <p className="error" role="alert">{error}</p>}

      {loading ? <p className="quiet-text">Loading compliance results…</p> : results.length === 0 ? (!waiting && !mapping && <p className="empty">
        No results for this subject. <button className="linklike" onClick={onEvidence}>Check uploaded evidence</button>
      </p>) : (
        <>
          <p className="quiet-text small">{results.length} mapped rows for this subject. {counts.insufficient_evidence
            ? `${counts.insufficient_evidence} have unconfirmed evidence. A suggested passage is a lead for review.` : ""}</p>
          <div className="stat-tiles" role="group" aria-label="Filter by status">
            {Object.keys(STATUS).filter((k) => counts[k]).map((k) => (
              <button key={k} type="button" aria-pressed={status.includes(k)} className={`stat-tile tone-${STATUS_TONE[k]}${status.includes(k) ? " on" : ""}`}
                onClick={() => setStatus((s) => (s.includes(k) ? s.filter((x) => x !== k) : [...s, k]))}>
                <strong className="num">{counts[k]}</strong><span>{STATUS[k]}</span></button>
            ))}
          </div>
          <div className="toolbar">
            <SearchBox value={q} onChange={setQ} label="Search compliance" placeholder="Words in the requirement, remark or quote" />
            <Segmented label="Review" size="sm" value={review} onChange={setReview} options={[
              { value: "all", label: "All", count: results.length }, { value: "pending", label: "To review", count: pending },
              { value: "done", label: "Reviewed", count: results.length - pending }]} />
          </div>
          <ul className="comp-cards">
            {list.slice(0, limit).map((r) => (
              <ResultRow key={r.result_id} r={r} req={byReq[r.requirement_id]} canReview={canReview} onItem={onItem}
                selected={selected.includes(r.result_id)} onSelect={(on) => setSelected((s) => on ? [...s, r.result_id] : s.filter((x) => x !== r.result_id))}
                onChanged={load} />
            ))}
          </ul>
          {list.length === 0 && <p className="quiet-text">Nothing matches.</p>}
          {list.length > limit && <button className="more-btn" onClick={() => setLimit((l) => l + PAGE * 2)}>Show more <span className="quiet-text small">({list.length - limit} left)</span></button>}
        </>
      )}
      {canReview && selected.length > 0 && (
        <div className="select-bar pop" role="region" aria-label="Selected rows">
          <strong>{selected.length} selected</strong>
          <button onClick={() => oem("request")}>Request OEM sign-off</button>
          {oemDocs.length > 0 ? oemDocs.map((d) => (
            <button key={d.document_version_id} onClick={() => oem("confirm", d.document_version_id)}>Confirm with {d.filename}</button>
          )) : <span className="small">To confirm, upload the OEM&apos;s reply to the tender as "OEM confirmation".</span>}
          <button className="quiet" onClick={() => setSelected([])}>Clear</button>
        </div>
      )}
      {me.permissions.includes("export.create") && <ComplianceExports tenderId={tenderId} />}
      {me.permissions.includes("price.view") && <Scoring tenderId={tenderId} reqs={reqs} />}
    </div>
  );
}

function ResultRow({ r, req, canReview, onItem, selected, onSelect, onChanged }: { r: ComplianceResult; req?: ExtractedRequirement;
  canReview: boolean; onItem: (r: ExtractedRequirement) => void; selected: boolean; onSelect: (on: boolean) => void; onChanged: () => Promise<void> }) {
  const [edit, setEdit] = useState(false);
  const [status, setStatus] = useState<ComplianceStatus>(r.reviewed_value?.status ?? r.status);
  const [remark, setRemark] = useState(r.reviewed_value?.remark ?? r.remark_draft);
  const [err, setErr] = useState<string | null>(null);
  const ev = r.evidence[0];
  const shown = r.reviewed_value?.status ?? r.status;
  async function review(body: ComplianceReview) {
    setErr(null);
    try {
      await api.reviewResult(r.result_id, r.row_version ?? 1, body);
      setEdit(false);
      await onChanged();
    } catch (e) {
      setErr(e instanceof ApiError ? e.problem.title : String(e));
    }
  }
  return (
    <li data-testid="compliance-row" className={`comp-card tone-${STATUS_TONE[shown] ?? "quiet"}${r.stale ? " stale" : ""}${selected ? " picked" : ""}`}>
      <div className="comp-top">
        <span className={`badge badge-${STATUS_TONE[shown] ?? "quiet"}`}>{STATUS[shown] ?? shown}</span>
        {req ? <button className="comp-req" onClick={() => onItem(req)} title="Open this requirement on its page">{req.text.length > 260 ? `${req.text.slice(0, 260)}…` : req.text}</button>
          : <span className="quiet-text">Requirement replaced</span>}
        {canReview && (
          <button type="button" className={`pick-tick${selected ? " on" : ""}`} role="checkbox" aria-checked={selected} aria-label="Select for OEM sign-off"
            onClick={() => onSelect(!selected)}>{selected ? "✓" : ""}</button>
        )}
      </div>
      {r.stale && <p className="alert small">The requirement changed since this was mapped; map again.</p>}
      {ev ? (
        <blockquote className="comp-quote">“{ev.quote.length > 260 ? `${ev.quote.slice(0, 260)}…` : ev.quote}”
          <a href={`${api.contentUrl(ev.document_version_id) ?? "#"}#page=${ev.page}`} target="_blank" rel="noreferrer">Open page {ev.page}</a></blockquote>
      ) : <p className="quiet-text small">No quote from our papers.</p>}
      {(r.reviewed_value?.remark ?? r.remark_draft) && <p className="small comp-remark"><span className="quiet-text">Remark: </span>{r.reviewed_value?.remark ?? r.remark_draft}</p>}
      <div className="comp-foot">
        <span className={`st st-${r.review_status}`}>{REVIEW[r.review_status]}</span>
        {r.oem_state && r.oem_state !== "none" && <span className="badge badge-quiet">{OEM[r.oem_state]}</span>}
        {r.reasoning && <span className="quiet-text small comp-why" title={r.reasoning}>{r.reasoning}</span>}
        {canReview && !edit && (
          <span className="review-btns">
            {r.review_status === "pending" && <button className="small-btn primary" onClick={() => review({ action: "approve" })}>Approve</button>}
            <button className="quiet small-btn" onClick={() => setEdit(true)}>Correct</button>
          </span>
        )}
      </div>
      {edit && (
        <div className="mini-form">
          <Segmented label="Corrected status" size="sm" value={status} onChange={setStatus}
            options={Object.entries(STATUS).map(([k, l]) => ({ value: k as ComplianceStatus, label: l }))} />
          <input value={remark} onChange={(e) => setRemark(e.target.value)} aria-label="Remark" placeholder="Remark for the compliance sheet" />
          <div className="row">
            <button className="small-btn primary" onClick={() => review({ action: "correct", status, remark, reason_code: "wrong_value" })}>Save</button>
            <button className="quiet small-btn" onClick={() => review({ action: "reject", reason_code: "false_item" })}>Reject the row</button>
            <button className="quiet small-btn" onClick={() => setEdit(false)}>Cancel</button>
          </div>
        </div>
      )}
      {err && <span className="error small">{err}</span>}
    </li>
  );
}

export function ComplianceExports({ tenderId, reviewedDefault = false }: { tenderId: string; reviewedDefault?: boolean }) {
  const [note, setNote] = useState<string | null>(null);
  const [onlyReviewed, setOnlyReviewed] = useState(reviewedDefault);
  async function get(kind: ExportKind) {
    try {
      const f = await api.exportFile(tenderId, kind, onlyReviewed);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(f.blob);
      a.download = f.filename;
      a.click();
      URL.revokeObjectURL(a.href);
      setNote(`${f.filename}: ${f.rows ?? "all"} row(s), ${f.warnings} warning(s)${f.warnings ? "; they are listed in the file" : ""}.`);
    } catch (e) {
      setNote(e instanceof ApiError ? e.problem.title : String(e));
    }
  }
  return (
    <section className="checks export-card">
      <h3>Export</h3>
      <Switch label="Reviewed rows only" checked={onlyReviewed} onChange={setOnlyReviewed} />
      <div className="moves">
        <button onClick={() => get("compliance_xlsx")}>Compliance sheet (Excel)</button>
        <button onClick={() => get("compliance_docx")}>Compliance sheet (Word)</button>
        <button className="quiet" onClick={() => get("json_bundle")}>All results (JSON)</button>
      </div>
      {note && <p className="quiet-text small">{note}</p>}
    </section>
  );
}

function Scoring({ tenderId, reqs }: { tenderId: string; reqs: ExtractedRequirement[] }) {
  const rules = reqs.filter((r) => r.category === "scoring");
  const [rule, setRule] = useState(rules[0]?.requirement_id ?? "");
  const [x, setX] = useState("0.30");
  const [bidders, setBidders] = useState<ScoreBidder[]>([{ name: "Us", technical: 80, price: 100 }, { name: "Competitor A", technical: 85, price: 110 }]);
  const [res, setRes] = useState<ScoreResult | null>(null);
  const [err, setErr] = useState<string | null>(null);
  async function run() {
    setErr(null);
    try {
      setRes(await api.score(tenderId, { method: "qcbs", commercial_weight: parseFloat(x), bidders, rule_requirement_id: rule, ours: bidders[0]?.name }));
    } catch (e) {
      setErr(e instanceof ApiError ? e.problem.title : String(e));
    }
  }
  const set = (i: number, k: keyof ScoreBidder, v: string) =>
    setBidders((b) => b.map((x, j) => (j === i ? { ...x, [k]: k === "name" ? v : Number(v) } : x)));
  return (
    <details className="checks disclose">
      <summary>Score estimate (QCBS)</summary>
      <p className="quiet-text small">S = (lowest price / price) × X × 100 + (marks / highest marks) × (1 − X) × 100. The weight X and the rule come from a
        scoring requirement a person has reviewed. The first row is your bid.</p>
      {rules.length === 0 ? <p className="quiet-text">No scoring rule was extracted from this tender.</p> : (
        <>
          <div className="moves">
            <label className="field grow"><span>Scoring rule</span>
              <select value={rule} onChange={(e) => setRule(e.target.value)} aria-label="Scoring rule">
                {rules.map((r) => <option key={r.requirement_id} value={r.requirement_id}>{r.text.slice(0, 120)}</option>)}
              </select></label>
            <label className="field"><span>Price weight X</span><input value={x} onChange={(e) => setX(e.target.value)} inputMode="decimal" aria-label="Price weight X" /></label>
          </div>
          <table className="checks-table">
            <thead><tr><th>Bidder</th><th>Technical marks</th><th>Price</th><th>Score</th><th>Rank</th></tr></thead>
            <tbody>{bidders.map((b, i) => (
              <tr key={i}>
                <td><input value={b.name} onChange={(e) => set(i, "name", e.target.value)} aria-label={`Bidder ${i + 1} name`} /></td>
                <td><input value={b.technical} onChange={(e) => set(i, "technical", e.target.value)} inputMode="decimal" aria-label={`Bidder ${i + 1} marks`} /></td>
                <td><input value={b.price} onChange={(e) => set(i, "price", e.target.value)} inputMode="decimal" aria-label={`Bidder ${i + 1} price`} /></td>
                <td className="num">{res?.bidders.find((r) => r.name === b.name)?.score?.toFixed(1) ?? ""}</td>
                <td>{res?.bidders.find((r) => r.name === b.name)?.rank ?? ""}</td>
              </tr>))}</tbody>
          </table>
          <div className="moves">
            <button className="quiet" onClick={() => setBidders((b) => [...b, { name: `Competitor ${String.fromCharCode(65 + b.length - 1)}`, technical: 0, price: 1 }])}>Add bidder</button>
            <button className="primary" onClick={run}>Calculate</button>
          </div>
          {res?.price_to_win != null && <p>Your bid ranks first at a price of <strong className="num">{res.price_to_win.toLocaleString("en-IN")}</strong> or less, if the other marks and prices hold.</p>}
          {res && res.price_to_win == null && <p className="quiet-text">No price makes your bid rank first with these marks.</p>}
          {err && <p className="error small">{err}</p>}
        </>
      )}
    </details>
  );
}
