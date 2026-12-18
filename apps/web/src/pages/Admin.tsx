// Administration (P6b, D-013, FR-19, FR-21): accounts and roles, the AI provider, and requests to delete a closed
// tender's files. Administrators manage access, not tender content. Changing someone's roles or password signs them out.
// D-018: people as cards with role chips and an on/off switch; adding a person and setting a password open in a panel.
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError, type Me } from "../api";
import type { RetentionRequest, User } from "../api/client";
import { fmtDate } from "./Tenders";
import { AiSettingsPanel } from "../components/AiSettingsPanel";
import { Chips, Drawer, SearchBox, Segmented, Switch } from "../components/ui";

const ROLES: [string, string][] = [["bid_desk", "Bid desk"], ["sales", "Sales"], ["presales", "Pre-sales"], ["finance", "Finance"],
  ["commercial", "Commercial"], ["manager", "Manager"], ["admin", "Administrator"], ["ai_steward", "AI steward"], ["viewer", "Viewer"]];
const ROLE_HINT: Record<string, string> = {
  bid_desk: "Adds tenders and documents", sales: "Owns the customer", presales: "Technical compliance", finance: "EMD and turnover",
  commercial: "Prices and terms", manager: "Go / no-go, deletes tenders", admin: "People and settings", ai_steward: "AI settings and packs", viewer: "Reads only",
};

export function Admin({ me }: { me: Me }) {
  const people = me.permissions.includes("user.manage");
  const ai = me.permissions.includes("ai.configure");
  const [view, setView] = useState<"people" | "ai" | "requests">(people ? "people" : "ai");
  if (!people && !ai) return <p className="page-pad">Only an administrator can open this page.</p>;
  return (
    <main className="page-pad admin">
      <header className="page-head">
        <div><h1>Administration</h1><p className="quiet-text">Who can sign in and what they may do, and where the AI runs.</p></div>
        {people && ai && (
          <Segmented label="Section" value={view} onChange={setView} options={[
            { value: "people", label: "People" }, { value: "ai", label: "AI provider" }, { value: "requests", label: "Deletion requests" }]} />
        )}
      </header>
      <div className="view" key={view}>
        {view === "ai" && ai && <AiSettingsPanel />}
        {view !== "ai" && people && <UsersAdmin me={me} view={view} />}
      </div>
    </main>
  );
}

function UsersAdmin({ me, view }: { me: Me; view: "people" | "requests" }) {
  const [users, setUsers] = useState<User[] | null>(null);
  const [requests, setRequests] = useState<RetentionRequest[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [roleFilter, setRoleFilter] = useState<string[]>([]);
  const [adding, setAdding] = useState(false);
  const [pwFor, setPwFor] = useState<User | null>(null);
  const load = useCallback(async () => {
    try {
      const [u, r] = await Promise.all([api.users(), api.retentionRequests()]);
      setUsers(u);
      setRequests(r);
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  async function act(f: () => Promise<unknown>) {
    setError(null);
    try {
      await f();
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
      throw e;
    }
  }
  const shown = useMemo(() => {
    const t = q.trim().toLowerCase();
    return (users ?? []).filter((u) => (!t || `${u.display_name} ${u.email}`.toLowerCase().includes(t))
      && (!roleFilter.length || roleFilter.some((r) => u.roles.includes(r))));
  }, [users, q, roleFilter]);
  const pending = requests.filter((r) => r.state === "pending");

  if (view === "requests") {
    return (
      <section className="card-section">
        <h2>Requests to delete a closed tender&apos;s files</h2>
        <p className="quiet-text small">Approving deletes the tender&apos;s original files and parses; the record, decisions and audit trail stay.
          Someone other than the requester must decide. A manager can also delete a whole tender from its More menu.</p>
        {error && <p className="error">{error}</p>}
        {requests.length === 0 ? <p className="empty">No requests.</p> : (
          <ul className="card-list">{requests.map((r) => (
            <li key={r.request_id} className="item-card">
              <div className="grow"><strong>{r.tender_title}</strong><span className="quiet-text small">{r.reason}</span>
                <span className="quiet-text small">{r.requested_by} · {fmtDate(r.requested_at)}</span></div>
              {r.state === "pending" ? <div className="row-actions">
                <button className="danger" onClick={() => act(() => api.decideRetention(r.request_id, true)).catch(() => undefined)}>Approve deletion</button>
                <button className="quiet" onClick={() => act(() => api.decideRetention(r.request_id, false)).catch(() => undefined)}>Reject</button></div>
                : <span className={`badge badge-${r.state === "approved" ? "stop" : "quiet"}`}>{r.state}</span>}
            </li>
          ))}</ul>
        )}
      </section>
    );
  }

  return (
    <section className="card-section">
      <div className="toolbar">
        <SearchBox value={q} onChange={setQ} label="Find a person" placeholder="Name or email" />
        <button className="primary" onClick={() => setAdding(true)}>+ Add person</button>
      </div>
      <Chips label="Role" value={roleFilter} onChange={setRoleFilter}
        items={ROLES.filter(([r]) => users?.some((u) => u.roles.includes(r))).map(([r, l]) => ({ value: r, label: l, count: users!.filter((u) => u.roles.includes(r)).length }))} />
      {pending.length > 0 && <p className="alert">{pending.length} request(s) to delete files are waiting for a decision.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {users === null ? <p className="quiet-text">Loading…</p> : (
        <ul className="people">
          {shown.map((u) => {
            const self = u.user_id === me.user_id;
            return (
              <li key={u.user_id} data-testid="user-row" className={`person-card${u.is_active ? "" : " inactive"}`}>
                <div className="person-top">
                  <span className="avatar lg" aria-hidden="true">{u.display_name.replace(/[^\p{L}\p{N}\s]/gu, "").split(/\s+/).filter(Boolean).map((w) => w[0]).join("").slice(0, 2).toUpperCase()}</span>
                  <div className="grow"><strong>{u.display_name}{self && <span className="quiet-text small"> (you)</span>}</strong><span className="quiet-text small">{u.email}</span></div>
                  <span className={`badge badge-${u.two_step ? "ok" : "warn"}`} title="Two-step sign-in">{u.two_step ? "2-step on" : "2-step not set"}</span>
                </div>
                <div className="role-chips" role="group" aria-label={`Roles of ${u.display_name}`}>
                  {ROLES.map(([r, l]) => {
                    const on = u.roles.includes(r);
                    return (
                      <button key={r} type="button" className={`fchip${on ? " on" : ""}`} aria-pressed={on} disabled={!u.is_active || (self && r === "admin")}
                        title={ROLE_HINT[r]} onClick={() => act(() => api.updateUser(u.user_id, { roles: on ? u.roles.filter((x) => x !== r) : [...u.roles, r] })).catch(() => undefined)}>
                        {l}</button>
                    );
                  })}
                </div>
                <div className="person-foot">
                  <Switch label="Can sign in" checked={u.is_active} disabled={self}
                    onChange={(v) => act(() => api.updateUser(u.user_id, { is_active: v })).catch(() => undefined)} />
                  <button className="quiet small-btn" onClick={() => setPwFor(u)}>Set password</button>
                </div>
              </li>
            );
          })}
          {shown.length === 0 && <li className="quiet-text">No one matches.</li>}
        </ul>
      )}
      <Drawer open={adding} onClose={() => setAdding(false)} title="Add a person">
        <AddUser onAdd={async (u) => { await act(() => api.createUser(u)); setAdding(false); }} />
      </Drawer>
      <Drawer open={!!pwFor} onClose={() => setPwFor(null)} title={`New password for ${pwFor?.display_name ?? ""}`}>
        <SetPassword onSet={async (pw) => { await act(() => api.setPassword(pwFor!.user_id, pw)); setPwFor(null); }} />
      </Drawer>
    </section>
  );
}

function AddUser({ onAdd }: { onAdd: (u: { email: string; display_name: string; roles: string[]; password: string }) => Promise<void> }) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [roles, setRoles] = useState<string[]>(["bid_desk"]);
  const [pw, setPw] = useState("");
  const [err, setErr] = useState<string | null>(null);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      await onAdd({ email: email.trim(), display_name: name.trim(), roles, password: pw });
      setEmail(""); setName(""); setPw("");
    } catch (x) {
      setErr(x instanceof ApiError ? x.problem.title : String(x));
    }
  }
  return (
    <form className="stack-form" onSubmit={submit} aria-label="Add a person">
      <label className="field"><span>Name</span><input value={name} onChange={(e) => setName(e.target.value)} required aria-label="Name" autoFocus /></label>
      <label className="field"><span>Email</span><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required aria-label="Email" /></label>
      <div className="field"><span>Roles</span>
        <Chips label="Roles" value={roles} onChange={setRoles} items={ROLES.map(([r, l]) => ({ value: r, label: l }))} /></div>
      <label className="field"><span>First password <span className="quiet-text small">(at least 12 characters; they change it after signing in)</span></span>
        <input type="password" value={pw} minLength={12} onChange={(e) => setPw(e.target.value)} required aria-label="First password" autoComplete="new-password" /></label>
      {err && <p className="error">{err}</p>}
      <button type="submit" className="primary" disabled={!roles.length}>Add person</button>
    </form>
  );
}

function SetPassword({ onSet }: { onSet: (pw: string) => Promise<void> }) {
  const [pw, setPw] = useState("");
  const [err, setErr] = useState<string | null>(null);
  return (
    <form className="stack-form" onSubmit={async (e) => {
      e.preventDefault(); setErr(null);
      try { await onSet(pw); setPw(""); } catch (x) { setErr(x instanceof ApiError ? x.problem.title : String(x)); }
    }}>
      <p className="quiet-text small">They are signed out everywhere and use this password next time.</p>
      <label className="field"><span>New password</span>
        <input type="password" value={pw} minLength={12} onChange={(e) => setPw(e.target.value)} required aria-label="New password" autoComplete="new-password" autoFocus /></label>
      {err && <p className="error">{err}</p>}
      <button type="submit" className="primary">Set password</button>
    </form>
  );
}
