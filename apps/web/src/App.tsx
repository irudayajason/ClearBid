// App shell (T-401; redesign 4 Dec 2026): the wordmark, the main menu as sliding bubbles, and the signed-in person
// behind an avatar. Each page eases in when the route changes.
import { useEffect, useRef, useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api, MOCK, type Me } from "./api";
import { BubbleNav } from "./components/BubbleNav";
import { CommandPalette } from "./components/CommandPalette";
import { Admin } from "./pages/Admin";
import { Company } from "./pages/Company";
import { Improve } from "./pages/Improve";
import { MyTasks } from "./pages/MyTasks";
import { Login } from "./pages/Login";
import { TwoStepSetup } from "./pages/TwoStepSetup";
import { Tenders } from "./pages/Tenders";
import { Workspace } from "./pages/Workspace";

export const ROLE_LABEL: Record<string, string> = {
  bid_desk: "Bid desk", sales: "Sales", presales: "Pre-sales", finance: "Finance", commercial: "Commercial", manager: "Manager",
  admin: "Administrator", ai_steward: "AI steward", viewer: "Viewer",
};

export function App() {
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  const refresh = () => api.me().then(setMe).catch(() => setMe(null));
  useEffect(() => { refresh(); }, []);

  if (me === undefined) return <div className="boot" aria-busy="true"><span className="logo-mark">T</span></div>;
  return (
    <BrowserRouter>
      <Shell me={me} onSignedOut={() => setMe(null)} refresh={refresh} />
    </BrowserRouter>
  );
}

function Shell({ me, onSignedOut, refresh }: { me: Me | null; onSignedOut: () => void; refresh: () => void }) {
  const loc = useLocation();
  const nav = useNavigate();
  const ready = me && !me.two_step?.pending;
  const items = ready ? [
    { key: "/", label: "Tenders" },
    { key: "/tasks", label: "My tasks" },
    { key: "/company", label: "Company" },
    ...((me.permissions.includes("triage.manage") || me.permissions.includes("pack.activate")) ? [{ key: "/improve", label: "Improvement" }] : []),
    ...((me.permissions.includes("user.manage") || me.permissions.includes("ai.configure")) ? [{ key: "/admin", label: "Administration" }] : []),
  ] : [];
  const [finding, setFinding] = useState(false);
  useEffect(() => {
    if (!ready) return;
    const key = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setFinding((f) => !f); } };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [ready]);
  const mac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);
  const section = loc.pathname.startsWith("/tenders") ? "/" : items.find((i) => i.key !== "/" && loc.pathname.startsWith(i.key))?.key ?? "/";

  return (
    <>
      <header className="topbar">
        <Link to="/" className="wordmark"><span className="logo-mark" aria-hidden="true">C</span><span className="wm-text">ClearBid</span></Link>
        {ready ? <BubbleNav mode="nav" tone="dark" label="Main menu" items={items} active={section} onSelect={(k) => nav(k)} /> : <span />}
        <div className="who">
          {ready && <button className="find-btn" onClick={() => setFinding(true)} aria-label="Search everything">
            <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M20 20l-3.5-3.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
            <span className="find-text">Search</span><kbd>{mac ? "⌘K" : "Ctrl K"}</kbd></button>}
          {MOCK && <span className="mock-note" title="Data comes from contract examples, not real analysis">Example data</span>}
          {me && <Person me={me} onSignedOut={onSignedOut} />}
        </div>
      </header>
      {!me ? <div className="route"><Login onDone={refresh} /></div> : me.two_step?.pending ? <div className="route"><TwoStepSetup me={me} onDone={refresh} /></div> : (
        <div className="route" key={loc.pathname}>
          <Routes location={loc}>
            <Route path="/" element={<Tenders me={me} />} />
            <Route path="/tenders/:id" element={<Workspace me={me} />} />
            <Route path="/company" element={<Company me={me} />} />
            <Route path="/tasks" element={<MyTasks me={me} />} />
            <Route path="/admin" element={<Admin me={me} />} />
            <Route path="/improve" element={<Improve me={me} />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </div>
      )}
      {ready && <CommandPalette open={finding} onClose={() => setFinding(false)} />}
    </>
  );
}

function Person({ me, onSignedOut }: { me: Me; onSignedOut: () => void }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);
  const initials = me.display_name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase();
  const roles = me.roles.map((r) => ROLE_LABEL[r] ?? r).join(", ");
  return (
    <div ref={box} style={{ position: "relative" }}>
      <button className="avatar-btn" aria-haspopup="menu" aria-expanded={open} aria-label={`${me.display_name}, account menu`} onClick={() => setOpen((o) => !o)}>
        <span className="avatar" aria-hidden="true">{initials}</span><span className="avatar-name">{me.display_name.split(" ")[0]}</span>
      </button>
      {open && (
        <div className="bubble-menu" role="menu" aria-label="Account">
          <div className="who-card"><strong>{me.display_name}</strong><span className="quiet-text small">{roles}</span>
            {me.email && <span className="quiet-text small">{me.email}</span>}</div>
          <hr />
          <button role="menuitem" className="menu-item action" onClick={() => api.logout().then(onSignedOut)}>Sign out</button>
        </div>
      )}
    </div>
  );
}
