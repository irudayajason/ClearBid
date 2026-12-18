// D-018: one search box for everything - tenders, requirements, words inside any tender's pages and company papers.
// Opens with Ctrl+K or Cmd+K, or the search button in the top bar. Arrow keys move, Enter opens.
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import type { SearchAll } from "../api/client";
import { CATEGORY_LABEL } from "./FolderUpload";
import { Snippet } from "./ui";

type Row = { key: string; group: string; title: string; sub?: string; snippet?: string; go: () => void };

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState<SearchAll | null>(null);
  const [busy, setBusy] = useState(false);
  const [at, setAt] = useState(0);
  const nav = useNavigate();
  const list = useRef<HTMLUListElement>(null);

  useEffect(() => { if (open) { setQ(""); setRes(null); setAt(0); } }, [open]);
  useEffect(() => {
    const text = q.trim();
    if (!open || text.length < 2) { setRes(null); return; }
    setBusy(true);
    const t = setTimeout(() => api.searchAll(text).then(setRes).catch(() => setRes(null)).finally(() => setBusy(false)), 220);
    return () => clearTimeout(t);
  }, [q, open]);

  const rows = useMemo<Row[]>(() => {
    if (!res) return [];
    const go = (to: string) => () => { onClose(); nav(to); };
    return [
      ...res.tenders.map((t) => ({ key: `t${t.tender_id}`, group: "Tenders", title: t.title, sub: [t.reference, t.buyer].filter(Boolean).join(" · "), go: go(`/tenders/${t.tender_id}`) })),
      ...res.requirements.map((r) => ({ key: `r${r.requirement_id}`, group: "Requirements", title: r.text.length > 140 ? `${r.text.slice(0, 140)}…` : r.text,
        sub: `${r.tender_title}${r.page ? ` · p. ${r.page}` : ""}`, go: go(`/tenders/${r.tender_id}?tab=documents&req=${r.requirement_id}`) })),
      ...res.passages.map((p, i) => ({ key: `p${p.document_version_id}${p.page}${i}`, group: "Inside the documents", title: `${p.filename} · p. ${p.page}`,
        sub: p.tender_title ?? "Company library", snippet: p.snippet,
        go: p.tender_id ? go(`/tenders/${p.tender_id}?tab=documents&doc=${p.document_version_id}&page=${p.page}`) : go("/company") })),
      ...res.company.map((c) => ({ key: `c${c.document_version_id}`, group: "Company papers", title: c.filename,
        sub: [CATEGORY_LABEL[c.category] ?? c.category, c.folder].filter(Boolean).join(" · "), go: go("/company") })),
    ];
  }, [res, nav, onClose]);

  useEffect(() => { setAt(0); }, [rows.length]);
  useEffect(() => { list.current?.querySelector<HTMLElement>(`[data-i="${at}"]`)?.scrollIntoView?.({ block: "nearest" }); }, [at]);

  if (!open) return null;
  let last = "";
  return (
    <div className="modal-wrap palette-wrap" role="presentation">
      <div className="drawer-backdrop" onClick={onClose} />
      <div className="palette pop" role="dialog" aria-modal="true" aria-label="Search everything"
        onKeyDown={(e) => {
          if (e.key === "Escape") onClose();
          else if (e.key === "ArrowDown") { e.preventDefault(); setAt((a) => Math.min(a + 1, rows.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setAt((a) => Math.max(a - 1, 0)); }
          else if (e.key === "Enter" && rows[at]) { e.preventDefault(); rows[at].go(); }
        }}>
        <div className="palette-input">
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M20 20l-3.5-3.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search tenders, requirements, pages and company papers"
            aria-label="Search everything" role="combobox" aria-expanded={rows.length > 0} aria-controls="palette-list" />
          <kbd>Esc</kbd>
        </div>
        <ul className="palette-list" id="palette-list" role="listbox" ref={list}>
          {q.trim().length < 2 && <li className="palette-hint">Type at least two letters. Try “EMD”, a tender number, “ISO 27001” or a buyer.</li>}
          {busy && !res && <li className="palette-hint">Searching…</li>}
          {res && !rows.length && !busy && <li className="palette-hint">Nothing found.</li>}
          {rows.map((r, i) => {
            const head = r.group !== last ? (last = r.group) : null;
            return (
              <li key={r.key} role="presentation">
                {head && <span className="palette-group">{head}</span>}
                <button role="option" aria-selected={i === at} data-i={i} className={`palette-row${i === at ? " on" : ""}`} onMouseEnter={() => setAt(i)} onClick={r.go}>
                  <strong>{r.title}</strong>
                  {r.sub && <span className="quiet-text small">{r.sub}</span>}
                  {r.snippet && <span className="palette-snip"><Snippet text={r.snippet} /></span>}
                </button>
              </li>
            );
          })}
        </ul>
        <footer className="palette-foot"><span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>Enter</kbd> open</span></footer>
      </div>
    </div>
  );
}
