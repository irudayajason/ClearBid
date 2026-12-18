// Improvement (P7, D-014, FR-43, FR-45). Reviewers' corrections arrive here. An AI steward or manager keeps the ones
// that matter as regression cases; a new intelligence pack (model and rule settings) must pass every case before it
// can be activated, and the previous pack can be restored in one click.
import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError, type Me } from "../api";
import type { FeedbackItem, FeedbackList, Pack, RegressionCase } from "../api/client";
import { fmtDate } from "./Tenders";

const REASON: Record<string, string> = { wrong_value: "Wrong value", wrong_category: "Wrong category", missed_item: "Missed item", false_item: "Not a requirement",
  bad_evidence: "Bad evidence", parse_error: "Reading error", ocr_error: "OCR error", other: "Other", none: "None" };

export function Improve({ me }: { me: Me }) {
  const [fb, setFb] = useState<FeedbackList | null>(null);
  const [cases, setCases] = useState<RegressionCase[]>([]);
  const [packs, setPacks] = useState<Pack[]>([]);
  const [error, setError] = useState<string | null>(null);
  const triage = me.permissions.includes("triage.manage");
  const steward = me.permissions.includes("pack.activate");
  const load = useCallback(async () => {
    try {
      const [f, c, p] = await Promise.all([triage ? api.feedback() : Promise.resolve(null), triage ? api.regressionCases() : Promise.resolve([]), api.packs()]);
      setFb(f);
      setCases(c);
      setPacks(p);
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }, [triage]);
  useEffect(() => { load(); }, [load]);
  async function act(f: () => Promise<unknown>) {
    setError(null);
    try {
      await f();
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }
  const active = packs.find((p) => p.state === "active");
  return (
    <main className="page-pad improve">
      <h1>Improvement</h1>
      <p className="quiet-text">Reviewers&apos; corrections, the regression set built from them, and the versioned settings the worker runs with.</p>
      {error && <p className="error">{error}</p>}

      {fb && (
        <section className="checks">
          <h2>Corrections from review</h2>
          <p className="quiet-text small">By reason: {Object.entries(fb.by_reason).map(([k, n]) => `${REASON[k] ?? k} ${n}`).join(", ") || "none"}.
            By extractor: {Object.entries(fb.by_extractor).map(([k, n]) => `${k} ${n}`).join(", ") || "none"}.</p>
          {fb.items.length === 0 ? <p className="quiet-text">No corrections yet.</p> : (
            <table className="checks-table">
              <thead><tr><th>Item</th><th>Correction</th><th>Triage</th><th /></tr></thead>
              <tbody>{fb.items.map((f) => <FeedbackRow key={f.feedback_id} f={f} onTriage={(s, exp) => act(() => api.triage(f.feedback_id, s, exp))} />)}</tbody>
            </table>
          )}
          <p className="quiet-text small">Regression set: <span className="num">{cases.length}</span> case(s). Every new pack must pass all of them.</p>
        </section>
      )}

      <section className="checks">
        <h2>Intelligence packs</h2>
        <p className="quiet-text small">Active: {active ? `${active.version}, since ${fmtDate(active.activated_at)}` : "none (built-in defaults)"}.</p>
        <table className="checks-table">
          <thead><tr><th>Version</th><th>Settings</th><th>Gate</th><th>State</th><th /></tr></thead>
          <tbody>{packs.map((p) => (
            <tr key={p.pack_id} data-testid="pack-row">
              <td className="num">{p.version}{p.notes && <span className="t-ref">{p.notes}</span>}</td>
              <td><code className="settings">{JSON.stringify(p.settings)}</code></td>
              <td>{p.gate ? <span className={p.gate_passed ? "ok" : "mod-mandatory"}>{p.gate.passed} of {p.gate.total} passed{p.gate_current ? "" : " (out of date)"}</span>
                : <span className="quiet-text">Not evaluated</span>}</td>
              <td>{p.state === "active" ? <strong>Active</strong> : p.state === "retired" ? "Retired" : "Draft"}</td>
              <td className="right">{steward && p.state !== "active" && <>
                <button className="small-btn quiet" onClick={() => act(() => api.evaluatePack(p.pack_id))}>Evaluate</button>
                <button className="small-btn" disabled={!p.gate_passed} onClick={() => act(() => api.activatePack(p.pack_id))}
                  title={p.gate_passed ? "" : "Evaluate it on the current regression set; every case must pass"}>Activate</button></>}</td>
            </tr>))}</tbody>
        </table>
        {steward && packs.some((p) => p.state === "retired" && p.activated_at) && (
          <button className="quiet" onClick={() => act(() => api.rollbackPack())}>Roll back to the previous pack</button>
        )}
        {steward && <NewPack onCreate={(v, s, n) => act(() => api.createPack(v, s, n))} />}
      </section>
    </main>
  );
}

function FeedbackRow({ f, onTriage }: { f: FeedbackItem; onTriage: (s: "regression" | "dismissed" | "new", exp?: { present: boolean; category?: string }) => void }) {
  return (
    <tr data-testid="feedback-row">
      <td>{f.target_text ?? f.target_id}{f.source && <span className="t-ref">p. {f.source.page} · {f.category} · {f.found_by?.join(", ") ?? "unknown"}</span>}</td>
      <td>{f.action === "reject" ? "Rejected" : "Corrected"}: {REASON[f.reason_code] ?? f.reason_code}{f.comment && <span className="t-ref">{f.comment}</span>}
        <span className="t-ref">{f.reviewer}, {fmtDate(f.created_at)}</span></td>
      <td>{f.triage_state === "regression" ? "In the regression set" : f.triage_state === "dismissed" ? "Dismissed" : "New"}</td>
      <td className="right">
        {f.triage_state !== "regression" && f.source && (
          <button className="small-btn" onClick={() => onTriage("regression", f.action === "reject" ? { present: false } : { present: true })}
            title={f.action === "reject" ? "Future packs must not produce this item" : "Future packs must still produce this item"}>Keep as a case</button>
        )}
        {f.triage_state !== "dismissed" && <button className="small-btn quiet" onClick={() => onTriage("dismissed")}>Dismiss</button>}
      </td>
    </tr>
  );
}

function NewPack({ onCreate }: { onCreate: (version: string, settings: Record<string, unknown>, notes?: string) => void }) {
  const [version, setVersion] = useState("");
  const [settings, setSettings] = useState('{\n  "table_row_min_words": 8,\n  "skip_contents_windows": true,\n  "number_words": true\n}');
  const [notes, setNotes] = useState("");
  const [err, setErr] = useState<string | null>(null);
  function submit(e: FormEvent) {
    e.preventDefault();
    try {
      onCreate(version.trim(), JSON.parse(settings), notes.trim() || undefined);
      setErr(null);
    } catch {
      setErr("Settings must be valid JSON");
    }
  }
  return (
    <form className="add-record" onSubmit={submit} aria-label="New pack">
      <label className="field"><span>Version</span><input value={version} onChange={(e) => setVersion(e.target.value)} placeholder="1.1.0" required aria-label="Pack version" /></label>
      <label className="field grow"><span>Settings (model, model_options, skip_contents_windows, number_words, table_row_min_words)</span>
        <textarea rows={5} value={settings} onChange={(e) => setSettings(e.target.value)} aria-label="Pack settings" /></label>
      <label className="field grow"><span>Notes</span><input value={notes} onChange={(e) => setNotes(e.target.value)} aria-label="Pack notes" /></label>
      <button type="submit">Create draft</button>
      {err && <p className="error small">{err}</p>}
    </form>
  );
}
