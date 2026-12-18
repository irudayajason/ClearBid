// D-018: ask anything about this tender. The answer comes from the AI provider chosen under Administration, using only
// passages of this tender's documents; every quote it relies on is checked against its passage by the hub, and each one
// opens its page. An answer with no checked quote says so plainly.
// 7 Dec 2026: friendlier. A greeting gets a warm reply (no AI call), passage marks like [2, 3] become page labels that open
// the page, and each answer offers up to 3 follow-up questions to tap.
import { FormEvent, Fragment, useEffect, useRef, useState, type ReactNode } from "react";
import { api, ApiError } from "../api";
import type { ChatTurn, Citation } from "../api/client";
import { Drawer } from "./ui";

const STARTERS = [
  "What is the EMD and how is it paid?",
  "What turnover and experience are needed?",
  "What are the key dates?",
  "Which documents must be uploaded with the bid?",
  "What could get the bid rejected?",
  "What did the pre-bid replies change?",
];
const STATUS: Record<string, { label: string; tone: string }> = {
  supported: { label: "Backed by the documents", tone: "ok" },
  unsupported: { label: "Not backed by a quote: check yourself", tone: "review" },
  not_found: { label: "Not found in this tender", tone: "quiet" },
  no_answer: { label: "No usable answer", tone: "quiet" },
  chat: { label: "", tone: "chat" },
};

export function AskPanel({ tenderId, open, onClose, onSource, name }: { tenderId: string; open: boolean; onClose: () => void;
  onSource: (c: Citation) => void; name?: string }) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { if (open) api.chat(tenderId).then(setTurns).catch(() => setTurns([])); }, [open, tenderId]);
  useEffect(() => { end.current?.scrollIntoView?.({ block: "end", behavior: "smooth" }); }, [turns.length, busy]);

  async function ask(question: string) {
    const text = question.trim();
    if (text.length < 2 || busy) return;
    setBusy(text); setError(null); setQ("");
    try {
      const t = await api.ask(tenderId, text);
      setTurns((cur) => [...cur, t]);
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
      setQ(text);
    } finally {
      setBusy(null);
    }
  }
  const submit = (e: FormEvent) => { e.preventDefault(); ask(q); };

  return (
    <Drawer open={open} onClose={onClose} title={<><span className="spark" aria-hidden="true">✦</span> Ask about this tender</>} wide>
      <div className="chat">
        {turns.length === 0 && !busy && (
          <div className="chat-empty">
            <p className="chat-hello">Hi{name ? ` ${name.split(" ")[0]}` : ""}! 👋 I've read this tender's documents.</p>
            <p>Ask me anything in your own words. I answer only from this tender, and show the page for every fact.</p>
            <div className="starter-grid">
              {STARTERS.map((s) => <button key={s} className="starter" onClick={() => ask(s)}>{s}</button>)}
            </div>
          </div>
        )}
        {turns.map((t, i) => <Turn key={t.chat_id} t={t} onSource={onSource} onAsk={i === turns.length - 1 && !busy ? ask : undefined} />)}
        {busy && (
          <>
            <div className="bubble-q rise">{busy}</div>
            <div className="bubble-a thinking" aria-live="polite"><span className="dots"><i /><i /><i /></span> Reading the documents…</div>
          </>
        )}
        <div ref={end} />
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <form className="chat-form" onSubmit={submit}>
        <textarea value={q} onChange={(e) => setQ(e.target.value)} rows={2} placeholder="e.g. Is a CERT-In empanelment needed?" aria-label="Your question"
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(q); } }} />
        <button className="primary" disabled={!!busy || q.trim().length < 2} aria-label="Ask">Ask</button>
      </form>
      <p className="quiet-text small chat-foot">AI answer, labelled as such. Quotes are checked against the documents; the answer is not a review.</p>
    </Drawer>
  );
}

/** Text with the model's passage marks ([2] or [2, 3, 8]) turned into page labels that open the page. Marks for a passage
 * whose quote was not found in the text are left out: only checked sources are shown. */
function Cited({ text, cites, onSource }: { text: string; cites: Citation[]; onSource: (c: Citation) => void }) {
  const parts = text.replace(/\]\s*\[/g, ", ").replace(/\s*(\[\d+(?:\s*,\s*\d+)*\])([.,;:!?])/g, "$2$1").split(/\s*\[(\d+(?:\s*,\s*\d+)*)\]/);
  const out: ReactNode[] = [];
  parts.forEach((part, i) => {
    if (i % 2 === 0) { if (part) out.push(<Fragment key={i}>{part}</Fragment>); return; }
    const seen = new Set<string>();
    part.split(",").map((n) => cites.find((c) => c.passage === Number(n.trim()))).forEach((c, k) => {
      if (!c || seen.has(`${c.document_version_id}:${c.page}`)) return;
      seen.add(`${c.document_version_id}:${c.page}`);
      out.push(<button key={`${i}-${k}`} type="button" className="pg-chip num" onClick={() => onSource(c)} title={`Open ${c.filename}, page ${c.page}`}>p. {c.page}</button>);
    });
  });
  return <>{out}</>;
}

function Turn({ t, onSource, onAsk }: { t: ChatTurn; onSource: (c: Citation) => void; onAsk?: (q: string) => void }) {
  const st = STATUS[t.status] ?? STATUS.no_answer;
  const lines = t.answer.split(/\n+/).filter(Boolean);
  return (
    <>
      <div className="bubble-q rise">{t.question}{t.asked_by && <small>{t.asked_by}</small>}</div>
      <div className={`bubble-a rise tone-${st.tone}`}>
        {st.label && <span className={`chip chip-${st.tone === "ok" ? "ok" : st.tone === "review" ? "review" : "quiet"}`}><span className="chip-dot" />{st.label}</span>}
        {/* The direct answer first, in one sentence; the related details under it. Older answers have no short_answer. */}
        {t.short_answer && <p className="answer-lead"><Cited text={t.short_answer} cites={t.citations} onSource={onSource} /></p>}
        {lines.length > 0 && (
          <div className={`answer${t.short_answer ? " answer-more" : ""}`}>{lines.map((l, i) => {
            const li = l.trim().startsWith("- ");
            return <p key={i} className={li ? "li" : undefined}><Cited text={li ? l.trim().slice(2) : l} cites={t.citations} onSource={onSource} /></p>;
          })}</div>
        )}
        {t.citations.length > 0 && (
          <details className="cites-box">
          <summary>Where this comes from <span className="num">({t.citations.length})</span></summary>
          <ul className="cites">
            {t.citations.map((c, i) => (
              <li key={i}>
                <button className="cite" onClick={() => onSource(c)} title="Open this page">
                  <span className="cite-n num">{c.passage}</span>
                  <span className="cite-q">“{c.quote}”</span>
                  <span className="cite-src">{c.filename} · p. <span className="num">{c.page}</span></span>
                </button>
              </li>
            ))}
          </ul>
          </details>
        )}
        {onAsk && !!t.follow_ups?.length && (
          <div className="follow-ups" role="group" aria-label="Ask next">
            {t.follow_ups.map((f) => <button key={f} type="button" className="follow-up" onClick={() => onAsk(f)}>{f}</button>)}
          </div>
        )}
        {t.model && <span className="ai-foot">✦ {t.model}{t.latency_ms ? ` · ${(t.latency_ms / 1000).toFixed(1)} s` : ""}{t.dropped_quotes ? ` · ${t.dropped_quotes} quote(s) not found in the text were dropped` : ""}</span>}
      </div>
    </>
  );
}
