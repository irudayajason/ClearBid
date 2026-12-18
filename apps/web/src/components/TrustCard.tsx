// D-018: "Can I believe this?" in one card. Each check says what was verified, by code, and what still needs a person.
// The hub works it out (GET /tenders/{id}/trust); nothing here is a model's opinion.
import type { Trust } from "../api/client";
import { DOC_TYPE_LABEL } from "./GuidedPanel";
import { StateDot } from "./ui";

const ACTION_LABEL: Record<string, string> = {
  reread: "Read again", review: "Review items", ai: "Run the AI check", changes: "See changes", conflicts: "See conflicts",
  types: "Check types", upload: "Add documents",
};
// "reread" and "ai" start work; the others open a tab.
const ACTION_TAB: Record<string, string> = { review: "documents", changes: "changes", conflicts: "conflicts", types: "steps", upload: "steps" };
const OVERALL: Record<string, string> = {
  ok: "Every check passed", warn: "Usable, with gaps to close", stop: "Something is missing: do not rely on it yet", wait: "Still reading",
};
const DOC_STATE: Record<string, string> = { read: "Read", reading: "Reading…", failed: "Could not be read", waiting: "Waiting", not_pdf: "Kept, not read" };

export function TrustCard({ trust, onAction, compact }: { trust: Trust; onAction: (a: string) => void; compact?: boolean }) {
  const r = trust.requirements;
  return (
    <section className={`trust trust-${trust.overall}${compact ? " compact" : ""}`} aria-label="How far the results can be trusted">
      <div className="trust-head">
        <div className="trust-ring" style={{ ["--p" as string]: `${trust.score}%` }} aria-hidden="true"><span className="num">{trust.score}</span></div>
        <div>
          <span className="eyebrow">Can I rely on this?</span>
          <h3>{OVERALL[trust.overall] ?? trust.overall}</h3>
          {r.total > 0 && <p className="quiet-text small"><span className="num">{(r.total - r.no_source).toLocaleString("en-IN")}</span> of{" "}
            <span className="num">{r.total.toLocaleString("en-IN")}</span> items carry a quote checked against their page. People have reviewed{" "}
            <span className="num">{r.reviewed.toLocaleString("en-IN")}</span>.</p>}
        </div>
      </div>
      <ul className="trust-checks">
        {trust.checks.map((c) => (
          <li key={c.key} className={`tc tc-${c.state}`}>
            <StateDot state={c.state} />
            <div className="tc-text"><strong>{c.label}</strong><span>{c.detail}</span></div>
            {c.action && ACTION_LABEL[c.action] && (
              <button className={c.state === "stop" ? "primary small-btn" : "small-btn"} onClick={() => onAction(ACTION_TAB[c.action!] ?? c.action!)}>
                {ACTION_LABEL[c.action]}
              </button>
            )}
          </li>
        ))}
      </ul>
      {!compact && trust.documents.length > 0 && (
        <details className="disclose">
          <summary>Each document</summary>
          <table className="trust-docs">
            <thead><tr><th>File</th><th>Type</th><th>State</th><th className="num">Pages</th><th className="num">Items</th><th>AI check</th></tr></thead>
            <tbody>
              {trust.documents.map((d) => (
                <tr key={d.document_version_id} className={d.state === "failed" ? "row-stop" : ""}>
                  <td className="doc-name">{d.filename}</td>
                  <td>{DOC_TYPE_LABEL[d.doc_type] ?? d.doc_type}{d.type_source === "detected" && <span className="quiet-text small"> · detected</span>}</td>
                  <td><StateDot state={d.state === "read" ? "ok" : d.state === "failed" ? "stop" : "wait"}>{DOC_STATE[d.state] ?? d.state}</StateDot></td>
                  <td className="num">{d.pages_total != null ? `${d.pages_ok}/${d.pages_total}` : "–"}</td>
                  <td className="num">{d.requirements.toLocaleString("en-IN")}</td>
                  <td>{d.ai_checked ? "Done" : "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </section>
  );
}
