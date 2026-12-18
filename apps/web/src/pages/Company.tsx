// Company records (P6a, D-011, FR-26): the facts the eligibility check compares tenders with - turnover per year,
// net worth, incorporation date, registrations, certificates with validity, past orders and staff count. Expired
// certificates are flagged. Records are retired, never deleted. P5 (D-012) adds documents and products below.
// D-018: three sections - papers (folder upload, sorted), facts for eligibility, products.
import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError, type Me } from "../api";
import type { CompanyEvidence, EvidenceKind, NewEvidence } from "../api/client";
import { EvidenceLibrary, Products } from "../components/EvidenceLibrary";
import { Segmented } from "../components/ui";

export const KIND_LABEL: Record<EvidenceKind, string> = {
  turnover: "Turnover (one financial year)", net_worth: "Net worth", incorporation: "Incorporation", registration: "Registration (MSE, start-up, GST)",
  certification: "Certificate", purchase_order: "Purchase or work order", completion_certificate: "Completion certificate",
  employee_count: "Staff count", financial_statement: "Financial statement", other: "Other",
};
const FIELDS: Record<EvidenceKind, ("amount" | "period" | "date" | "count" | "client")[]> = {
  turnover: ["amount", "period"], net_worth: ["amount", "period"], incorporation: ["date"], registration: [], certification: [],
  purchase_order: ["amount", "date", "client"], completion_certificate: ["date", "client"], employee_count: ["count"], financial_statement: ["period"], other: [],
};

export function inr(n?: number) {
  if (n == null) return "";
  if (n >= 1e7) return `Rs. ${(n / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 2 })} crore`;
  if (n >= 1e5) return `Rs. ${(n / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 2 })} lakh`;
  return `Rs. ${n.toLocaleString("en-IN")}`;
}

function factText(e: CompanyEvidence) {
  const f = e.fact;
  return [f.period, f.amount != null && inr(f.amount), f.date, f.count != null && `${f.count} staff`, f.client].filter(Boolean).join(" · ");
}

export function Company({ me }: { me: Me }) {
  const [items, setItems] = useState<CompanyEvidence[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const canEdit = me.permissions.includes("company.manage");
  const load = useCallback(() => api.companyEvidence().then(setItems).catch((e) => setError(e instanceof ApiError ? e.problem.title : String(e))), []);
  useEffect(() => { load(); }, [load]);

  async function retire(e: CompanyEvidence) {
    try {
      await api.updateEvidence(e.evidence_id, { is_active: false, row_version: e.row_version });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.problem.title : String(err));
    }
  }

  const [view, setView] = useState<"papers" | "facts" | "products">("papers");
  const kinds = Object.keys(KIND_LABEL) as EvidenceKind[];
  const expired = (items ?? []).filter((i) => i.expired).length;
  return (
    <main className="page-pad company">
      <header className="page-head">
        <div><h1>Company</h1><p className="quiet-text">What we can prove: our papers, the facts tenders ask about, and the products we offer.</p></div>
        <Segmented label="Section" value={view} onChange={setView} options={[
          { value: "papers", label: "Papers" }, { value: "facts", label: "Facts", count: items?.length ?? null }, { value: "products", label: "Products" }]} />
      </header>
      <div className="view" key={view}>
      {view === "papers" && <EvidenceLibrary me={me} />}
      {view === "products" && <Products me={me} />}
      {view === "facts" && <section className="library">
      <h2>Company records</h2>
      <p className="quiet-text small">The eligibility check on each tender compares its criteria with these records. A missing record shows as &quot;no data&quot;, never as met.</p>
      {error && <p className="error">{error}</p>}
      {expired > 0 && <p className="alert">{expired} record(s) have expired.</p>}
      {canEdit && <AddRecord onAdded={load} />}
      {items === null ? <p className="quiet-text">Loading…</p> : items.length === 0 ? <p className="empty">No records yet. Start with the last three years of turnover and the incorporation date.</p> : (
        <div className="cat-groups">{kinds.filter((k) => items.some((i) => i.kind === k)).map((k) => (
          <section key={k} className="cat-group">
            <h3>{KIND_LABEL[k]} <span className="seg-count num">{items.filter((i) => i.kind === k).length}</span></h3>
            <ul className="file-rows">
              {items.filter((i) => i.kind === k).map((e) => (
                <li key={e.evidence_id} data-testid="evidence-row">
                  <span className="file-main"><strong>{e.title}</strong>
                    <span className="quiet-text small">{[factText(e), e.tags.join(", ")].filter(Boolean).join(" · ")}</span></span>
                  {e.valid_to ? <span className={`badge badge-${e.expired ? "stop" : "ok"}`}>{e.expired ? "Expired" : "Valid to"} {e.valid_to}</span> : <span className="quiet-text small">No end date</span>}
                  {canEdit && <button className="quiet small-btn" onClick={() => retire(e)}>Retire</button>}
                </li>
              ))}
            </ul>
          </section>
        ))}</div>
      )}
      </section>}
      </div>
    </main>
  );
}

function AddRecord({ onAdded }: { onAdded: () => void }) {
  const [kind, setKind] = useState<EvidenceKind>("turnover");
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [unit, setUnit] = useState("crore");
  const [period, setPeriod] = useState("");
  const [date, setDate] = useState("");
  const [count, setCount] = useState("");
  const [client, setClient] = useState("");
  const [validTo, setValidTo] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const f = FIELDS[kind];

  async function add(ev: FormEvent) {
    ev.preventDefault();
    setErr(null);
    const mult = unit === "crore" ? 1e7 : unit === "lakh" ? 1e5 : 1;
    const fact: NewEvidence["fact"] = {};
    if (f.includes("amount") && amount) fact.amount = Math.round(parseFloat(amount) * mult);
    if (f.includes("period") && period) fact.period = period;
    if (f.includes("date") && date) fact.date = date;
    if (f.includes("count") && count) fact.count = parseInt(count, 10);
    if (f.includes("client") && client) fact.client = client;
    try {
      await api.createEvidence({ kind, title: title.trim() || period || KIND_LABEL[kind], fact, valid_to: validTo || null });
      setTitle(""); setAmount(""); setPeriod(""); setDate(""); setCount(""); setClient(""); setValidTo("");
      onAdded();
    } catch (e) {
      setErr(e instanceof ApiError ? e.problem.title : String(e));
    }
  }
  return (
    <form className="add-record" onSubmit={add} aria-label="Add a company record">
      <label className="field"><span>Kind</span>
        <select value={kind} onChange={(e) => setKind(e.target.value as EvidenceKind)} aria-label="Record kind">
          {(Object.keys(KIND_LABEL) as EvidenceKind[]).map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
        </select></label>
      <label className="field grow"><span>Title</span><input value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Record title"
        placeholder={kind === "certification" ? "ISO/IEC 27001:2022" : kind === "registration" ? "Udyam registration (MSE)" : ""} /></label>
      {f.includes("amount") && <>
        <label className="field"><span>Amount</span><input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} aria-label="Amount" /></label>
        <label className="field"><span>In</span><select value={unit} onChange={(e) => setUnit(e.target.value)} aria-label="Amount unit">
          <option value="crore">crore</option><option value="lakh">lakh</option><option value="rupees">rupees</option></select></label>
      </>}
      {f.includes("period") && <label className="field"><span>Financial year</span><input value={period} placeholder="FY 2024-25" onChange={(e) => setPeriod(e.target.value)} aria-label="Financial year" /></label>}
      {f.includes("date") && <label className="field"><span>Date</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} aria-label="Date" /></label>}
      {f.includes("count") && <label className="field"><span>Staff</span><input inputMode="numeric" value={count} onChange={(e) => setCount(e.target.value)} aria-label="Staff count" /></label>}
      {f.includes("client") && <label className="field"><span>Client</span><input value={client} onChange={(e) => setClient(e.target.value)} aria-label="Client" /></label>}
      {(kind === "certification" || kind === "registration") && <label className="field"><span>Valid to</span><input type="date" value={validTo} onChange={(e) => setValidTo(e.target.value)} aria-label="Valid to" /></label>}
      <button className="primary" type="submit">Add record</button>
      {err && <p className="error small">{err}</p>}
    </form>
  );
}
