// Review panel (P3-04; FR-16): approve, correct or reject one extracted item beside its evidence.
// The machine value is always shown; a correction is shown next to it, never in its place. Every action sends the
// item's row version (If-Match); if someone else changed it first, the panel says so and reloads (D-002).
import { FormEvent, useState } from "react";
import { ApiError } from "../api/client";
import type { HistoryEntry, ReasonCode, ReviewRequest, ReviewState } from "../api/client";
import type { ExtractedRequirement } from "../contracts/generated";
import { fmtDate } from "../pages/Tenders";

export const REASONS: Record<Exclude<ReasonCode, "none">, string> = {
  wrong_value: "Value is wrong",
  wrong_category: "Wrong category or field",
  false_item: "Not a real requirement",
  bad_evidence: "Quote or page is wrong",
  parse_error: "Text was misread from the PDF",
  ocr_error: "Scanned text was misread",
  missed_item: "Something was missed",
  other: "Other (explain in the comment)",
};
const STATUS_LABEL = { pending: "Not reviewed", approved: "Approved", corrected: "Corrected", rejected: "Rejected" };
const ACTION_LABEL = { approve: "Approved", correct: "Corrected", reject: "Rejected", add_missing: "Added" };

export function showValue(v: { value: unknown; unit?: string | null } | null | undefined) {
  if (!v) return "";
  return `${String(v.value)}${v.unit && v.unit !== "IST" ? ` ${v.unit}` : ""}`;
}

type Props = {
  item: ExtractedRequirement;
  state: ReviewState | undefined;
  history: HistoryEntry[];
  canReview: boolean;
  submit: (review: ReviewRequest, rowVersion: number) => Promise<unknown>;
  onChanged: () => void | Promise<void>;
};

export function ReviewPanel({ item, state, history, canReview, submit, onChanged }: Props) {
  const [mode, setMode] = useState<"none" | "correct" | "reject">("none");
  const [value, setValue] = useState("");
  const [reason, setReason] = useState<ReasonCode | "">("");
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "error" | "ok"; text: string } | null>(null);
  const status = state?.review_status ?? "pending";
  const numeric = typeof item.normalized?.value === "number";

  function open(m: "correct" | "reject") {
    setMode(m);
    setMessage(null);
    setReason("");
    setComment("");
    setValue(m === "correct" && item.normalized?.value != null ? String(item.normalized.value) : "");
  }

  async function send(review: ReviewRequest) {
    if (!state) return;
    setBusy(true);
    setMessage(null);
    try {
      await submit(review, state.row_version);
      setMode("none");
      setMessage({ kind: "ok", text: `${ACTION_LABEL[review.action]}.` });
      await onChanged();
    } catch (e) {
      if (e instanceof ApiError && e.problem.code === "E_STALE_VERSION") {
        setMessage({ kind: "error", text: "Someone changed this item since you opened it. The latest version is now shown: check it and try again." });
        setMode("none");
        await onChanged();
      } else {
        setMessage({ kind: "error", text: e instanceof ApiError ? e.problem.title : "Could not save the review" });
      }
    } finally {
      setBusy(false);
    }
  }

  function onCorrect(e: FormEvent) {
    e.preventDefault();
    const raw = value.trim();
    if (!raw) return setMessage({ kind: "error", text: "Enter the corrected value." });
    const v = numeric ? Number(raw.replace(/,/g, "")) : raw;
    if (numeric && Number.isNaN(v)) return setMessage({ kind: "error", text: "This field is a number; enter digits only." });
    if (!reason) return setMessage({ kind: "error", text: "Choose why the value is wrong." });
    send({ target_id: item.requirement_id, action: "correct", after: { value: v, unit: item.normalized?.unit ?? null },
           reason_code: reason, comment: comment.trim() || null });
  }

  function onReject(e: FormEvent) {
    e.preventDefault();
    if (!reason) return setMessage({ kind: "error", text: "Choose a reason for rejecting this item." });
    send({ target_id: item.requirement_id, action: "reject", reason_code: reason, comment: comment.trim() || null });
  }

  const reasonSelect = (
    <label>
      Reason
      <select value={reason} onChange={(e) => setReason(e.target.value as ReasonCode)} aria-label="Reason">
        <option value="">Choose…</option>
        {Object.entries(REASONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select>
    </label>
  );

  return (
    <div className="review" data-testid="review-panel">
      <h3>Review</h3>
      <p>
        <span className={`st st-${status}`}>{STATUS_LABEL[status]}</span>
        {state?.reviewed_by_name && <span className="quiet-text small"> by {state.reviewed_by_name}, {fmtDate(state.reviewed_at)}</span>}
      </p>
      <dl className="values">
        <dt>Extracted by the system</dt>
        <dd>{item.text}</dd>
        {status === "corrected" && (
          <>
            <dt>Corrected to</dt>
            <dd data-testid="corrected-value"><strong>{showValue(state?.reviewed_value)}</strong></dd>
          </>
        )}
      </dl>

      {message && <p className={message.kind === "error" ? "error" : "ok"} role={message.kind === "error" ? "alert" : "status"}>{message.text}</p>}

      {canReview ? (
        mode === "none" ? (
          <div className="row">
            <button className="primary" disabled={busy || !state} onClick={() => send({ target_id: item.requirement_id, action: "approve" })}>
              {item.modality === "not_stated" ? "Confirm not stated" : "Approve"}
            </button>
            <button className="secondary" disabled={busy || !state} onClick={() => open("correct")}>Correct</button>
            <button className="secondary danger-text" disabled={busy || !state} onClick={() => open("reject")}>Reject</button>
          </div>
        ) : mode === "correct" ? (
          <form className="review-form" onSubmit={onCorrect}>
            <label>
              Correct value{item.normalized?.unit && item.normalized.unit !== "IST" ? ` (${item.normalized.unit})` : ""}
              <input value={value} onChange={(e) => setValue(e.target.value)} inputMode={numeric ? "decimal" : "text"} aria-label="Correct value" />
            </label>
            {reasonSelect}
            <label>Comment (optional)<input value={comment} onChange={(e) => setComment(e.target.value)} aria-label="Comment" /></label>
            <div className="row">
              <button type="submit" className="primary" disabled={busy}>Save correction</button>
              <button type="button" className="secondary" onClick={() => setMode("none")}>Cancel</button>
            </div>
          </form>
        ) : (
          <form className="review-form" onSubmit={onReject}>
            {reasonSelect}
            <label>Comment (optional)<input value={comment} onChange={(e) => setComment(e.target.value)} aria-label="Comment" /></label>
            <div className="row">
              <button type="submit" className="primary danger" disabled={busy}>Confirm rejection</button>
              <button type="button" className="secondary" onClick={() => setMode("none")}>Cancel</button>
            </div>
          </form>
        )
      ) : (
        <p className="quiet-text small">You can see this review but not change it.</p>
      )}

      <h4>History</h4>
      {history.length === 0 ? (
        <p className="quiet-text small">No reviews yet.</p>
      ) : (
        <ol className="history">
          {history.map((h) => (
            <li key={h.feedback_id}>
              <strong>{ACTION_LABEL[h.action]}</strong> by {h.reviewer_name}, {fmtDate(h.created_at)}
              {h.action === "correct" && h.after != null ? <> to <strong>{showValue(h.after as { value: unknown; unit?: string })}</strong></> : null}
              {h.reason_code !== "none" && <span className="quiet-text"> · {REASONS[h.reason_code as Exclude<ReasonCode, "none">]}</span>}
              {h.comment && <span className="quiet-text"> · “{h.comment}”</span>}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
