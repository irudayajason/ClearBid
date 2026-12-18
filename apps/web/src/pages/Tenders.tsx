// Portfolio dashboard (P4-02, D-006): every live tender with what needs doing on it - when it closes, how much of it
// has been reviewed, and what the documents disagree about. Counts come from GET /dashboard; nothing here is estimated.
import { CSSProperties, FormEvent, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { CountUp, Countdown, Stagger } from "../components/motion";
import { api, ApiError, type Me } from "../api";
import type { DashboardRow } from "../api/client";
import type { Tender } from "../contracts/generated";

export const STATE_LABEL: Record<string, string> = {
  draft: "Draft", processing: "Processing", analysis_ready: "Ready for review", go_no_go_pending: "Awaiting go/no-go",
  no_go: "No-go", in_preparation: "In preparation", final_review: "Final review", ready_to_submit: "Ready to submit",
  submitted: "Submitted", won: "Won", lost: "Lost", withdrawn: "Withdrawn", cancelled: "Cancelled",
};

// Chip tone per state: green when ready, ochre while working or waiting on a person, red when it ended badly.
export const STATE_TONE: Record<string, string> = {
  processing: "chip-review", analysis_ready: "chip-ok", go_no_go_pending: "chip-review", in_preparation: "chip-hot", final_review: "chip-hot",
  ready_to_submit: "chip-ok", submitted: "chip-ok", won: "chip-ok", no_go: "chip-stop", lost: "chip-stop", withdrawn: "chip-stop", cancelled: "chip-stop",
};

function greeting() {
  const h = Number(new Date().toLocaleString("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", hour12: false }));
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export function fmtDate(v?: string | null) {
  return v ? new Date(v).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short" }) : "Not stated";
}

const DAY = 86_400_000;
export function closesIn(v?: string | null): { text: string; tone: "" | "soon" | "past" } {
  if (!v) return { text: "Closing date not stated", tone: "" };
  const days = Math.ceil((new Date(v).getTime() - Date.now()) / DAY);
  if (days < 0) return { text: `Closed ${-days} day${days === -1 ? "" : "s"} ago`, tone: "past" };
  if (days === 0) return { text: "Closes today", tone: "soon" };
  return { text: `Closes in ${days} day${days === 1 ? "" : "s"}`, tone: days <= 7 ? "soon" : "" };
}

// Open deadlines first, nearest at the top; then tenders without a date; closed ones last, most recent first.
function byDeadline(a: DashboardRow, b: DashboardRow) {
  const key = (r: DashboardRow) => {
    const t = r.tender.submission_at ? new Date(r.tender.submission_at).getTime() : NaN;
    return Number.isNaN(t) ? [1, 0] : t >= Date.now() ? [0, t] : [2, -t];
  };
  const [ga, ta] = key(a), [gb, tb] = key(b);
  return ga - gb || ta - tb;
}

function pct(a: number, b: number) {
  return b ? Math.round((a / b) * 100) : 0;
}

export function Tenders({ me }: { me: Me }) {
  const [rows, setRows] = useState<DashboardRow[] | null>(null);
  const [archived, setArchived] = useState<Tender[] | null>(null);
  const [showArchived, setShowArchived] = useState(false);
  const [title, setTitle] = useState("");
  const [portal, setPortal] = useState<"gem" | "buyer_site" | "other">("gem");
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [found, setFound] = useState<Tender[] | null>(null);
  const [withTitle, setWithTitle] = useState(false);
  const nav = useNavigate();
  const canCreate = me.permissions.includes("tender.create");

  useEffect(() => {
    api.dashboard().then((d) => setRows(d.items)).catch((e) => setError(e instanceof ApiError ? e.problem.title : String(e)));
  }, []);
  useEffect(() => {
    if (showArchived && archived === null) api.tenders(true).then((p) => setArchived(p.items.filter((t) => t.archived_at)));
  }, [showArchived, archived]);

  // D-016: start with the files; the GeM bid's own title, number, buyer and dates fill the tender as it is sorted.
  async function startFromDocuments() {
    try {
      const t = await api.createTender({ title: `New tender, ${new Date().toLocaleDateString("en-IN", { dateStyle: "medium" })}`, portal, title_auto: true });
      nav(`/tenders/${t.tender_id}?tab=steps`);
    } catch (err) {
      setError(err instanceof ApiError ? err.problem.title : String(err));
    }
  }

  async function create(e: FormEvent) {
    e.preventDefault();
    try {
      const t = await api.createTender({ title, portal });
      nav(`/tenders/${t.tender_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.problem.title : String(err));
    }
  }

  const live = rows ?? [];
  const toReview = live.reduce((n, r) => n + r.requirements - r.reviewed, 0);
  const openConflicts = live.reduce((n, r) => n + r.conflicts_open, 0);
  const critical = live.reduce((n, r) => n + r.conflicts_critical, 0);
  const upcoming = live.map((r) => r.tender.submission_at).filter((d): d is string => !!d && new Date(d).getTime() > Date.now()).sort()[0];

  return (
    <main className="page-pad tenders">
      <section className="home-hero">
        <div className="rise">
          <span className="eyebrow">{greeting()}, {me.display_name.split(" ")[0]}</span>
          <h1>Tenders</h1>
          <p className="lede">{live.length ? <>You have <strong>{live.length}</strong> live bid{live.length === 1 ? "" : "s"}{toReview ? <> and <strong>{toReview.toLocaleString("en-IN")}</strong> requirements waiting for a person</> : null}.</>
            : "Every live bid, what it asks for, and what still needs a person."}</p>
        </div>
        {canCreate && (
          <div className="start-card rise" style={{ "--d": "120ms" } as CSSProperties}>
            <span className="eyebrow" style={{ color: "var(--stone)" }}>New bid</span>
            <button className="cta" onClick={startFromDocuments}>Start from documents <span className="arrow" aria-hidden="true">→</span></button>
            <p>Drop in the GeM bid and the RFP. The name, number, buyer and dates fill themselves in.</p>
            <button className="linklike small" aria-expanded={withTitle} onClick={() => setWithTitle((v) => !v)}>{withTitle ? "Hide" : "Or create with a title"}</button>
            <div className={`reveal${withTitle ? " open" : ""}`}>
              <div>
                <form className="new-tender" onSubmit={create}>
                  <label className="field"><span>Tender title</span>
                    <input placeholder="e.g. Bank of Baroda DPDP consent platform" value={title} onChange={(e) => setTitle(e.target.value)} required aria-label="Tender title" tabIndex={withTitle ? 0 : -1} />
                  </label>
                  <div className="row">
                    <select value={portal} onChange={(e) => setPortal(e.target.value as typeof portal)} aria-label="Portal" tabIndex={withTitle ? 0 : -1}>
                      <option value="gem">GeM</option><option value="buyer_site">Buyer website</option><option value="other">Other</option>
                    </select>
                    <button type="submit" tabIndex={withTitle ? 0 : -1}>Create tender</button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        )}
      </section>
      {error && <p className="error banner">{error}</p>}

      {rows !== null && rows.length > 0 && (
        <Stagger as="ul" className="stats" aria-label="Portfolio summary">
          {[
            <div key="a" className="stat"><span className="stat-n"><CountUp value={live.length} /></span><span className="stat-l">live tender{live.length === 1 ? "" : "s"}</span></div>,
            <div key="b" className="stat stat-accent"><span className="stat-n"><CountUp value={toReview} /></span><span className="stat-l">requirements not yet reviewed</span></div>,
            <div key="c" className={`stat${critical ? " stat-stop" : ""}`}>
              <span className="stat-n"><CountUp value={openConflicts} /></span>
              <span className="stat-l">open conflicts between documents{critical ? `, ${critical} critical` : ""}</span>
            </div>,
            <div key="d" className="stat"><span className="stat-date">{upcoming ? fmtDate(upcoming) : "None"}</span><span className="stat-l">next closing date</span></div>,
          ]}
        </Stagger>
      )}

      <form className="search-row" role="search" onSubmit={async (e) => { e.preventDefault(); setFound(q.trim() ? (await api.searchTenders(q.trim())).items : null); }}>
        <svg className="search-ico" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
        <input value={q} onChange={(e) => { setQ(e.target.value); if (!e.target.value) setFound(null); }} placeholder="Find any tender by title, reference or buyer" aria-label="Find a tender" />
        <button type="submit">Find</button>
      </form>
      {found && (found.length === 0 ? <p className="quiet-text found-list">No tender matches.</p> : (
        <ul className="archived-list found-list">{found.map((t) => (
          <li key={t.tender_id} className="rise"><Link to={`/tenders/${t.tender_id}`}>{t.title}</Link> <span className="quiet-text small">{STATE_LABEL[t.state] ?? t.state}
            {t.archived_at ? ", archived" : ""}</span></li>))}</ul>
      ))}

      {rows === null ? <p className="quiet-text">Loading…</p> : rows.length === 0 ? (
        <div className="empty-state rise">
          <span className="empty-ico" aria-hidden="true">↥</span>
          <h2>No tenders yet</h2>
          <p className="quiet-text">Start from documents: drop in the GeM bid and the RFP, and the rest follows step by step.</p>
        </div>
      ) : (
        <>
          <div className="section-head"><h2>Live bids</h2><span className="quiet-text small">Closest deadline first</span></div>
          <Stagger as="ul" className="tender-cards" step={60}>
            {[...rows].sort(byDeadline).map((r) => {
              const t = r.tender;
              const done = pct(r.reviewed, r.requirements);
              return (
                <article key={t.tender_id} className="tcard">
                  <div>
                    <Link to={`/tenders/${t.tender_id}`} className="tcard-title">{t.title}</Link>
                    <span className="tcard-sub">{[t.buyer, t.reference].filter(Boolean).join(" · ") || "Buyer not stated"}</span>
                    <div className="tcard-chips">
                      <span className={`chip ${STATE_TONE[t.state] ?? ""}`}>{r.processing ? "Reading documents…" : STATE_LABEL[t.state] ?? t.state}</span>
                      <Countdown at={t.submission_at} />
                    </div>
                  </div>
                  <div className="tcard-progress">
                    {r.requirements > 0 ? (
                      <>
                        <span><strong className="num">{done}%</strong> reviewed · <span className="num">{r.reviewed.toLocaleString("en-IN")} of {r.requirements.toLocaleString("en-IN")}</span></span>
                        <span className="bar" role="img" aria-label={`${done}% reviewed`}><span style={{ width: `${done}%` }} /></span>
                      </>
                    ) : <span className="quiet-text">{r.documents ? `${r.parsed} of ${r.documents} documents read` : "No documents yet"}</span>}
                  </div>
                  <div className="tcard-counts">
                    <span><b className="num">{r.mandatory.toLocaleString("en-IN")}</b>mandatory</span>
                    {r.conflicts_open > 0
                      ? <Link to={`/tenders/${t.tender_id}?tab=conflicts`} className={r.conflicts_critical ? "hot" : ""}><b className="num">{r.conflicts_open}</b>conflicts</Link>
                      : <span><b className="num">0</b>conflicts</span>}
                    {r.tasks_open ? <Link to={`/tenders/${t.tender_id}?tab=tasks`} className={r.tasks_overdue ? "hot" : ""}><b className="num">{r.tasks_open}</b>tasks</Link>
                      : <span><b className="num">0</b>tasks</span>}
                  </div>
                </article>
              );
            })}
          </Stagger>
        </>
      )}

      <div className="archived">
        <button className="quiet" onClick={() => setShowArchived((v) => !v)} aria-expanded={showArchived}>
          {showArchived ? "Hide archived tenders" : "Show archived tenders"}
        </button>
        {showArchived && (archived === null ? <p className="quiet-text">Loading…</p> : archived.length === 0 ? (
          <p className="quiet-text">No archived tenders.</p>
        ) : (
          <ul className="archived-list">
            {archived.map((t) => (
              <li key={t.tender_id} className="rise"><Link to={`/tenders/${t.tender_id}`}>{t.title}</Link> <span className="quiet-text small">archived {fmtDate(t.archived_at)}</span></li>
            ))}
          </ul>
        ))}
      </div>
    </main>
  );
}
