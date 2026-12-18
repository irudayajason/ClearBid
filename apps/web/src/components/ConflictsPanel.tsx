// Conflicts between the tender's documents (P4-02, D-006). Each one shows every document's value with its page and
// verified quote, a button that opens that page with the quote boxed, and - for reviewers - how it was settled.
// Under the list: every fact the check compared, agreeing or not, so the reader sees what was checked, not only
// what disagreed.
import { useState } from "react";
import { Segmented } from "./ui";
import type { ConflictCheck, ConflictStatus } from "../api/client";
import type { ConflictRecord, EvidenceReference } from "../contracts/generated";
import { fmtDate } from "../pages/Tenders";

export const CONFLICT_LABEL: Record<string, string> = {
  min_avg_turnover: "Minimum average annual turnover", mse_relaxation: "MSE relaxation in turnover or experience",
  startup_relaxation: "Startup relaxation in turnover or experience", past_experience_years: "Years of past experience",
  emd_amount: "EMD (bid security) amount", offer_validity_days: "Bid validity", epbg_percent: "Performance guarantee",
  bid_end: "Bid closing date and time", bid_opening: "Bid opening date and time",
};
export const conflictLabel = (attr: string) => CONFLICT_LABEL[attr.replace(/^gem\./, "")] ?? attr;
const STATUS: Record<string, string> = { open: "Open", resolved: "Resolved", raised_prebid: "Raised as a pre-bid query" };
const SEVERITY: Record<string, string> = { critical: "Critical", major: "Major", minor: "Minor" };

type Props = {
  conflicts: ConflictRecord[];
  checks: ConflictCheck[];
  checkedAt: string | null;
  docName: (versionId: string) => string;
  canResolve: boolean;
  canRun: boolean;
  running: boolean;
  onShow: (source: EvidenceReference) => void;
  onResolve: (id: string, status: ConflictStatus, note: string) => Promise<void>;
  onRun: () => void;
};

export function ConflictsPanel({ conflicts, checks, checkedAt, docName, canResolve, canRun, running, onShow, onResolve, onRun }: Props) {
  const open = conflicts.filter((c) => c.status === "open");
  return (
    <div className="conflicts">
      <div className="conflicts-head">
        <div>
          <h2>Conflicts between documents</h2>
          <p className="quiet-text">
            The GeM bid&apos;s own fields compared with what the RFP and other documents say. Fixed rules, no AI;
            every quote was found in the PDF.
          </p>
        </div>
        {canRun && <button onClick={onRun} disabled={running}>{running ? "Checking…" : "Check again"}</button>}
      </div>

      {conflicts.length === 0 ? (
        <p className="calm">{checkedAt ? "No conflicts: every fact found in more than one document agrees." : "Not checked yet. The check runs once every document has been read."}</p>
      ) : (
        <ol className="conflict-list">
          {conflicts.map((c) => <ConflictCard key={c.conflict_id} c={c} docName={docName} canResolve={canResolve} onShow={onShow} onResolve={onResolve} />)}
        </ol>
      )}
      {open.length > 0 && <p className="quiet-text small">Settle each one before pricing: ask in the pre-bid meeting, or record which document wins and why.</p>}

      {checks.length > 0 && (
        <section className="checks">
          <h3>What was compared</h3>
          <p className="quiet-text small">Last checked {fmtDate(checkedAt)}.</p>
          <table className="checks-table">
            <thead><tr><th>Fact</th><th>GeM bid says</th><th className="right">Statements elsewhere</th><th>Result</th></tr></thead>
            <tbody>
              {checks.map((k) => (
                <tr key={k.attribute}>
                  <td>{k.label}</td>
                  <td className="num">{k.gem}</td>
                  <td className="right num">{k.found}</td>
                  <td>{k.found === 0 ? <span className="quiet-text">Not stated elsewhere</span>
                    : k.differ ? <span className="mod-mandatory">{k.differ} differ{k.agree ? `, ${k.agree} agree` : ""}</span>
                      : <span className="ok">All agree</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </div>
  );
}

function ConflictCard({ c, docName, canResolve, onShow, onResolve }: { c: ConflictRecord; docName: (v: string) => string; canResolve: boolean;
  onShow: (s: EvidenceReference) => void; onResolve: (id: string, status: ConflictStatus, note: string) => Promise<void> }) {
  const [status, setStatus] = useState<ConflictStatus>(c.status === "open" ? "raised_prebid" : c.status as ConflictStatus);
  const [note, setNote] = useState(c.resolution ?? "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  async function save() {
    setBusy(true);
    setErr(null);
    try {
      await onResolve(c.conflict_id, status, note.trim() || (status === "open" ? "Reopened" : ""));
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <li className={`conflict c-${c.severity} st-c-${c.status}`} data-testid="conflict">
      <div className="conflict-title">
        <h3>{conflictLabel(c.attribute)}</h3>
        <span className={`sev sev-${c.severity}`}>{SEVERITY[c.severity] ?? c.severity}</span>
        <span className={`cstatus cs-${c.status}`}>{STATUS[c.status] ?? c.status}</span>
      </div>
      <table className="values">
        <tbody>
          {c.values.map((v, i) => (
            <tr key={i}>
              <th scope="row">{docName(v.source.document_version_id)}<span className="quiet-text small">, p. <span className="num">{v.source.page}</span></span></th>
              <td>
                <strong>{String(v.value)}</strong>
                <span className="quote-line">“{v.source.quote.length > 220 ? `${v.source.quote.slice(0, 220)}…` : v.source.quote}”</span>
              </td>
              <td className="right"><button className="quiet" onClick={() => onShow(v.source)}>Show in document</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      {c.resolution && c.status !== "open" && <p className="resolution"><strong>{STATUS[c.status]}:</strong> {c.resolution}</p>}
      {canResolve && (
        <div className="resolve">
          <Segmented label="Conflict status" size="sm" value={status} onChange={setStatus} options={[
            { value: "raised_prebid" as ConflictStatus, label: "Ask in pre-bid" }, { value: "resolved" as ConflictStatus, label: "Resolved" },
            { value: "open" as ConflictStatus, label: "Still open" }]} />
          <label className="field grow"><span>Note</span>
            <input value={note} onChange={(e) => setNote(e.target.value)} aria-label="Resolution note"
              placeholder={status === "resolved" ? "Which document wins, and why" : "What to ask, or why it is still open"} />
          </label>
          <button className="primary" onClick={save} disabled={busy || (status !== "open" && !note.trim())}>Save</button>
          {err && <p className="error small">{err}</p>}
        </div>
      )}
    </li>
  );
}
