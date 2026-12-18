// Go/no-go (P6a, D-011, FR-18, FR-27, FR-28). The brief puts the facts a Manager needs on one screen: what blocks a
// bid, what is unknown, how each eligibility criterion compares with the company's records, and how far review has
// got. The system never decides; the Manager records go or no-go with a reason. The lifecycle moves sit above, each
// with what blocks it, so nobody has to guess why a button is disabled.
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type Me } from "../api";
import type { Brief, EligibilityItem, Move, Transitions } from "../api/client";
import type { Tender } from "../contracts/generated";
import { fmtDate, STATE_LABEL } from "../pages/Tenders";

const RESULT: Record<string, string> = { met: "Met", not_met: "Not met", data_not_found: "No data", needs_review: "Needs a person" };

export function DecisionPanel({ tenderId, me, onTender, onItem, onGo, preparing = false }: {
  tenderId: string; me: Me; onTender: (t: Tender) => void; onItem: (requirementId: string) => void;
  onGo: (tab: string) => void; preparing?: boolean;
}) {
  const [tr, setTr] = useState<Transitions | null>(null);
  const [brief, setBrief] = useState<Brief | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    try {
      const [t, b] = await Promise.all([api.transitions(tenderId), api.brief(tenderId)]);
      setTr(t);
      setBrief(b);
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }, [tenderId]);
  useEffect(() => { load(); }, [load]);

  if (!tr || !brief) return <p className="quiet-text page-pad">{error ?? "Loading the brief…"} {error && <button onClick={load}>Retry</button>}</p>;
  const el = brief.eligibility;
  const canDecide = tr.state === "go_no_go_pending" && me.permissions.includes("decision.record");
  const needOverride = brief.blockers.some((b) => b.kind === "eligibility") || brief.gaps.some((g) => g.kind === "eligibility");

  async function moved(t: Tender) {
    onTender(t);
    await load();
  }

  if (preparing) return <section className="checks">
    <h3>Final review and submission</h3>
    <p className="quiet-text">{STATE_LABEL[tr.state] ?? tr.state}. ClearBid records the submission reference after you submit on the tender portal.</p>
    <Moves tr={tr} tenderId={tenderId} onMoved={moved} />
    {error && <p role="alert" className="error">{error}</p>}
  </section>;

  return (
    <div className="decision">
      <div className="conflicts-head">
        <div>
          <h2>Bid or no bid</h2>
          <p className="quiet-text">
            Status: <strong>{STATE_LABEL[tr.state] ?? tr.state}</strong>. The checks below use fixed rules on the extracted requirements and the
            company records; nothing here is a recommendation.
          </p>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      {tr.read_only && (
        <p className="banner archived-banner">This tender is closed ({STATE_LABEL[tr.state]}). It stays searchable and read-only.
          {me.permissions.includes("decision.record") && (
            <button className="quiet" onClick={async () => {
              const reason = window.prompt("Why should this tender's files be deleted? An administrator decides; records and outcome are kept.");
              if (!reason) return;
              try {
                await api.requestRetention(tenderId, reason);
                setError("Request sent to the administrators.");
              } catch (e) {
                setError(e instanceof ApiError ? e.problem.title : String(e));
              }
            }}>Ask to delete its files</button>
          )}
        </p>
      )}
      <Moves tr={tr} tenderId={tenderId} onMoved={moved} />
      {["in_preparation", "final_review", "ready_to_submit", "submitted"].includes(tr.state) &&
        <button className="primary" onClick={() => onGo("steps")}>Open Prepare bid</button>}

      <div className="brief-grid">
        <section className="brief-col">
          <h3>Blocks a bid</h3>
          {brief.blockers.length === 0 ? <p className="calm">Nothing blocks a bid.</p> : (
            <ul className="brief-list stop">{brief.blockers.map((b) => <li key={b.kind + b.ref}>{b.text}
              {b.kind === "conflict" && <> <button className="linklike" onClick={() => onGo("conflicts")}>Open Conflicts</button></>}</li>)}</ul>
          )}
          <h3>Unknown</h3>
          {brief.gaps.length === 0 ? <p className="calm">No gaps.</p> : (
            <ul className="brief-list warn">{[...brief.gaps.filter((g) => g.kind === "compliance"), ...brief.gaps.filter((g) => g.kind !== "compliance")]
              .slice(0, 30).map((g) => <li key={g.kind + g.ref}>{g.text}
                {g.kind === "compliance" && <> <button className="linklike" onClick={() => onGo("compliance")}>Open Compliance</button></>}</li>)}
              {brief.gaps.length > 30 && <li className="quiet-text">and {brief.gaps.length - 30} more</li>}</ul>
          )}
        </section>
        <section className="brief-col">
          <h3>Where it stands</h3>
          <dl className="brief-facts">
            {brief.deadlines.map((d) => (
              <div key={d.field}><dt>{d.label}</dt><dd className={d.passed ? "mod-mandatory" : ""}>{fmtDate(d.at)}
                <span className="quiet-text small"> · {d.passed ? `passed ${-d.days_left} day(s) ago` : `in ${d.days_left} day(s)`}</span></dd></div>
            ))}
            <div><dt>Conflicts</dt><dd><span className="num">{brief.conflicts.open}</span> open
              {brief.conflicts.critical_open > 0 && <span className="mod-mandatory">, {brief.conflicts.critical_open} critical</span>}</dd></div>
            <div><dt>Requirements reviewed</dt><dd><span className="num">{brief.reviews.reviewed}</span> of <span className="num">{brief.reviews.total}</span>
              {brief.reviews.pending_mandatory > 0 && <span className="quiet-text small"> · {brief.reviews.pending_mandatory} mandatory still pending</span>}</dd></div>
            <div><dt>Checklist</dt><dd><span className="num">{brief.checklist.done}</span> of <span className="num">{brief.checklist.total}</span> done</dd></div>
            {brief.amendments.total > 0 && <div><dt>Corrigenda</dt><dd><span className="num">{brief.amendments.open}</span> amendment(s) not yet read</dd></div>}
          </dl>
        </section>
      </div>

      <section className="checks">
        <div className="eligibility-head">
          <h3>Eligibility against the company records</h3>
          <p className="quiet-text small">
            <span className="num">{el.counts.met}</span> met, <span className="num">{el.counts.not_met}</span> not met,{" "}
            <span className="num">{el.counts.data_not_found}</span> with no data, <span className="num">{el.counts.needs_review}</span> for a person ·
            as on {el.assessed_on} · <Link to="/company">Company records</Link>
          </p>
        </div>
        {el.items.length === 0 ? <p className="quiet-text">No eligibility criteria were extracted.</p> : (
          <table className="checks-table elig-table">
            <thead><tr><th>Criterion</th><th>Required</th><th>Company has</th><th>Result</th></tr></thead>
            <tbody>{el.items.map((i) => <EligRow key={i.requirement_id} i={i} onItem={onItem} />)}</tbody>
          </table>
        )}
      </section>

      {canDecide && <DecisionForm tenderId={tenderId} needOverride={needOverride} critical={brief.conflicts.critical_open} onDone={moved} />}

      {(brief.decisions.length > 0 || tr.history.length > 0) && (
        <section className="checks">
          <h3>History</h3>
          <ul className="history">
            {brief.decisions.map((d) => (
              <li key={d.decided_at}><strong>{d.decision === "go" ? "Go" : "No-go"}</strong> by {d.decided_by}, {fmtDate(d.decided_at)}: {d.rationale}
                {d.override_reason && <span className="mod-mandatory"> (override: {d.override_reason})</span>}</li>
            ))}
            {tr.history.map((h, k) => (
              <li key={k} className="quiet-text">{STATE_LABEL[h.from_state] ?? h.from_state} → {STATE_LABEL[h.to_state] ?? h.to_state} by {h.actor ?? "someone"},{" "}
                {fmtDate(h.at)}{h.reason ? `: ${h.reason}` : ""}{h.portal_reference ? ` (portal reference ${h.portal_reference})` : ""}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function EligRow({ i, onItem }: { i: EligibilityItem; onItem: (id: string) => void }) {
  return (
    <tr data-testid="elig-row">
      <td><button className="linklike" onClick={() => onItem(i.requirement_id)}>{i.text.length > 200 ? `${i.text.slice(0, 200)}…` : i.text}</button>
        <span className="t-ref">{i.mandatory ? "Mandatory" : "Not mandatory"}{i.page ? `, p. ${i.page}` : ""}</span></td>
      <td>{i.threshold ?? <span className="quiet-text">Not read</span>}</td>
      <td>{i.company_value ?? <span className="quiet-text">Nothing recorded</span>}</td>
      <td><span className={`elig elig-${i.status}`}>{RESULT[i.status]}</span><span className="t-ref">{i.reason}</span></td>
    </tr>
  );
}

function Moves({ tr, tenderId, onMoved }: { tr: Transitions; tenderId: string; onMoved: (t: Tender) => Promise<void> }) {
  const [reason, setReason] = useState("");
  const [ref, setRef] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const moves = tr.allowed.filter((m) => !m.via);
  if (moves.length === 0) return null;
  const needsReason = moves.some((m) => m.permitted && m.needs_reason);
  const needsRef = moves.some((m) => m.permitted && m.needs_portal_reference);
  async function go(m: Move) {
    setBusy(true);
    setErr(null);
    try {
      await onMoved(await api.transition(tenderId, m.to_state, tr.row_version, { reason: reason.trim() || undefined, portal_reference: ref.trim() || undefined }));
      setReason("");
      setRef("");
    } catch (e) {
      setErr(e instanceof ApiError ? e.problem.title : String(e));
      if (e instanceof ApiError && e.problem.code === "E_STALE_VERSION") {
        const fresh = await api.tender(tenderId).catch(() => null);
        if (fresh) await onMoved(fresh);
      }
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="moves">
      {needsReason && <label className="field grow"><span>Reason</span><input value={reason} onChange={(e) => setReason(e.target.value)} aria-label="Reason for the move" /></label>}
      {needsRef && <label className="field"><span>Portal reference</span><input value={ref} onChange={(e) => setRef(e.target.value)} aria-label="Portal reference" /></label>}
      {moves.map((m) => (
        <div key={m.to_state} className="move">
          <button className={m.to_state === "cancelled" || m.to_state === "withdrawn" ? "" : "primary"} disabled={busy || !m.permitted || m.blocked_by.length > 0
            || (m.needs_reason && !reason.trim()) || (m.needs_portal_reference && !ref.trim())}
            onClick={() => go(m)} title={!m.permitted ? "Your role cannot make this move" : m.blocked_by.join("; ")}>{m.label}</button>
          {m.permitted && m.blocked_by.length > 0 && <span className="quiet-text small">{m.blocked_by.join("; ")}</span>}
        </div>
      ))}
      {err && <p className="error small">{err}</p>}
    </div>
  );
}

function DecisionForm({ tenderId, needOverride, critical, onDone }: { tenderId: string; needOverride: boolean; critical: number;
  onDone: (t: Tender) => Promise<void> }) {
  const [decision, setDecision] = useState<"go" | "no_go">("go");
  const [rationale, setRationale] = useState("");
  const [override, setOverride] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  async function save() {
    setBusy(true);
    setErr(null);
    try {
      const r = await api.decide(tenderId, decision, rationale.trim(), decision === "go" ? override.trim() || undefined : undefined);
      await onDone(r.tender);
    } catch (e) {
      setErr(e instanceof ApiError ? e.problem.title : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="checks decision-form" aria-label="Record the decision">
      <h3>Record the decision</h3>
      <div className="radio-row">
        <label><input type="radio" name="decision" checked={decision === "go"} onChange={() => setDecision("go")} /> Go: prepare the bid</label>
        <label><input type="radio" name="decision" checked={decision === "no_go"} onChange={() => setDecision("no_go")} /> No-go: do not bid</label>
      </div>
      {decision === "go" && critical > 0 && <p className="error small">{critical} critical conflict(s) are open. Resolve them before a go.</p>}
      <label className="field"><span>Why</span>
        <textarea rows={3} value={rationale} onChange={(e) => setRationale(e.target.value)} aria-label="Rationale" /></label>
      {decision === "go" && needOverride && (
        <label className="field"><span>Override: why bid although mandatory criteria are not met or unknown</span>
          <textarea rows={2} value={override} onChange={(e) => setOverride(e.target.value)} aria-label="Override reason" /></label>
      )}
      <button className="primary" disabled={busy || !rationale.trim() || (decision === "go" && (critical > 0 || (needOverride && override.trim().length < 10)))}
        onClick={save}>Record {decision === "go" ? "go" : "no-go"}</button>
      {err && <p className="error small">{err}</p>}
    </section>
  );
}
