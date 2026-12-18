// The company papers gathered and searched for this tender, sorted by category.
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError } from "../api";
import type { LibraryDocument, TenderLibraryDoc } from "../api/client";
import { CATEGORY_ICON, CATEGORY_LABEL, FolderUpload } from "./FolderUpload";
import { Chips, Drawer, SearchBox } from "./ui";

const today = () => new Date().toISOString().slice(0, 10);
const READ_BADGE = { ready: "Ready to map", reading: "Reading", failed: "Read failed", not_searchable: "No searchable text" };

export function ExpiryBadge({ validTo }: { validTo?: string | null }) {
  if (!validTo) return null;
  const days = Math.round((Date.parse(validTo) - Date.parse(today())) / 864e5);
  const tone = days < 0 ? "stop" : days <= 60 ? "warn" : "ok";
  return <span className={`badge badge-${tone}`}>{days < 0 ? "Expired" : "Valid to"} {validTo}</span>;
}

export function TenderLibraryPanel({ tenderId, canEdit, onChanged }: { tenderId: string; canEdit: boolean; onChanged?: (n: number) => void }) {
  const [docs, setDocs] = useState<TenderLibraryDoc[] | null>(null);
  const [q, setQ] = useState("");
  const [cats, setCats] = useState<string[]>([]);
  const [picking, setPicking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => api.tenderLibrary(tenderId).then((d) => { setDocs(d); onChanged?.(d.length); })
    .catch((e) => setError(e instanceof ApiError ? e.problem.title : String(e))), [tenderId, onChanged]);
  useEffect(() => { load(); }, [load]);
  const reading = docs?.some((d) => d.read_status === "reading");
  useEffect(() => {
    if (!reading) return;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [load, reading]);

  async function unlink(vid: string) {
    try {
      await api.linkLibrary(tenderId, [vid], false);
      setError(null);
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }

  const shown = useMemo(() => {
    const t = q.trim().toLowerCase();
    return (docs ?? []).filter((d) => (!cats.length || cats.includes(d.category)) &&
      (!t || `${d.filename} ${d.folder ?? ""} ${CATEGORY_LABEL[d.category] ?? ""}`.toLowerCase().includes(t)));
  }, [docs, q, cats]);
  const counts = (docs ?? []).reduce<Record<string, number>>((m, d) => ({ ...m, [d.category]: (m[d.category] ?? 0) + 1 }), {});
  const groups = Object.keys(CATEGORY_LABEL).filter((c) => shown.some((d) => d.category === c));

  return (
    <section className="tender-lib">
      <header className="panel-head">
        <div>
          <h2>Our evidence for this bid</h2>
          <p className="quiet-text small">Company mapping uses the files linked here. {docs?.some((d) => d.read_status) &&
            `${docs.filter((d) => d.read_status === "ready").length} of ${docs.length} files are searchable.`}</p>
        </div>
        {canEdit && <button onClick={() => setPicking(true)}>Add from library</button>}
      </header>
      {error && <p className="error">{error}</p>}
      {canEdit && <FolderUpload tenderId={tenderId} onDone={load} compact />}

      {docs && docs.length > 0 && (
        <div className="toolbar">
          <SearchBox value={q} onChange={setQ} label="Search our evidence" placeholder="Find a file, e.g. ISO, balance sheet" />
          <Chips label="Kind" value={cats} onChange={setCats}
            items={Object.keys(CATEGORY_LABEL).filter((c) => counts[c]).map((c) => ({ value: c, label: CATEGORY_LABEL[c], count: counts[c] }))} />
        </div>
      )}
      {docs === null ? <p className="quiet-text">Loading…</p> : docs.length === 0 ? (
        <p className="empty">Nothing gathered yet. Drop the folder the company gave you, or add files already in the library.</p>
      ) : shown.length === 0 ? <p className="quiet-text">No file matches.</p> : (
        <div className="cat-groups">
          {groups.map((c) => (
            <section key={c} className="cat-group">
              <h3><span aria-hidden="true">{CATEGORY_ICON[c]}</span> {CATEGORY_LABEL[c]} <span className="seg-count num">{shown.filter((d) => d.category === c).length}</span></h3>
              <ul className="file-rows">
                {shown.filter((d) => d.category === c).map((d) => (
                  <li key={d.document_version_id}>
                    <a href={api.contentUrl(d.document_version_id) ?? "#"} target="_blank" rel="noreferrer" className="file-name">{d.filename}</a>
                    {d.folder && <span className="quiet-text small folder-path">{d.folder}</span>}
                    {d.read_status && <span className={`badge badge-${d.read_status === "ready" ? "ok" : "warn"}`}>{READ_BADGE[d.read_status]}</span>}
                    <ExpiryBadge validTo={d.valid_to} />
                    {canEdit && <button className="quiet small-btn" onClick={() => unlink(d.document_version_id)} aria-label={`Take ${d.filename} off this bid`}>Remove</button>}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
      <LibraryPicker open={picking} onClose={() => setPicking(false)} tenderId={tenderId} have={new Set((docs ?? []).map((d) => d.document_version_id))} onAdded={load} />
    </section>
  );
}

function LibraryPicker({ open, onClose, tenderId, have, onAdded }: { open: boolean; onClose: () => void; tenderId: string; have: Set<string>; onAdded: () => void }) {
  const [all, setAll] = useState<LibraryDocument[]>([]);
  const [q, setQ] = useState("");
  const [sel, setSel] = useState<Set<string>>(new Set());
  useEffect(() => { if (open) { setSel(new Set()); api.libraryDocuments().then(setAll).catch(() => setAll([])); } }, [open]);
  const t = q.trim().toLowerCase();
  const list = all.filter((d) => !have.has(d.document_version_id) && (!t || `${d.filename} ${d.folder ?? ""} ${CATEGORY_LABEL[d.category ?? ""] ?? ""}`.toLowerCase().includes(t)));
  const toggle = (id: string) => setSel((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  return (
    <Drawer open={open} onClose={onClose} title="Add from the company library">
      <SearchBox value={q} onChange={setQ} label="Search the library" placeholder="File name, folder or kind" autoFocus />
      {list.length === 0 ? <p className="quiet-text">Nothing else in the library{t ? " matches" : ""}.</p> : (
        <ul className="pick-list">
          {list.map((d) => (
            <li key={d.document_version_id}>
              <button type="button" className={`pick${sel.has(d.document_version_id) ? " on" : ""}`} aria-pressed={sel.has(d.document_version_id)} onClick={() => toggle(d.document_version_id)}>
                <span className="pick-tick" aria-hidden="true">{sel.has(d.document_version_id) ? "✓" : ""}</span>
                <span className="pick-text"><strong>{d.filename}</strong><span className="quiet-text small">{CATEGORY_LABEL[d.category ?? "other"]}{d.folder ? ` · ${d.folder}` : ""}</span></span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="drawer-foot">
        <button className="primary" disabled={!sel.size} onClick={async () => { await api.linkLibrary(tenderId, [...sel], true); onAdded(); onClose(); }}>
          Add {sel.size || ""} file{sel.size === 1 ? "" : "s"}
        </button>
      </div>
    </Drawer>
  );
}
