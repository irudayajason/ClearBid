// D-018: search inside this tender's documents. Results are grouped by file; each opens its page.
import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { DocHit } from "../api/client";
import { DOC_TYPE_LABEL } from "./GuidedPanel";
import { Drawer, SearchBox, Snippet } from "./ui";

export function DocSearch({ tenderId, open, onClose, onOpen }: { tenderId: string; open: boolean; onClose: () => void; onOpen: (h: DocHit) => void }) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<DocHit[] | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!open) return;
    const text = q.trim();
    if (text.length < 2) { setHits(null); return; }
    setBusy(true);
    const t = setTimeout(() => api.searchTender(tenderId, text).then((r) => setHits(r.hits)).catch(() => setHits([])).finally(() => setBusy(false)), 250);
    return () => clearTimeout(t);
  }, [q, open, tenderId]);
  const groups = useMemo(() => {
    const m = new Map<string, DocHit[]>();
    for (const h of hits ?? []) m.set(h.document_version_id, [...(m.get(h.document_version_id) ?? []), h]);
    return [...m.values()];
  }, [hits]);
  return (
    <Drawer open={open} onClose={onClose} title="Search in the documents">
      <SearchBox value={q} onChange={setQ} label="Words to find in the documents" placeholder="e.g. turnover, CERT-In, penalty, EMD" autoFocus />
      <p className="quiet-text small">Every page of every file is searched. Words are matched in all their forms (bank, banks, banking).</p>
      {busy && <p className="working small">Searching…</p>}
      {hits && hits.length === 0 && !busy && <p className="quiet-text">Nothing found. Try fewer or other words.</p>}
      {groups.map((g) => (
        <section key={g[0].document_version_id} className="hit-group">
          <h3>{g[0].filename} <span className="quiet-text small">{DOC_TYPE_LABEL[g[0].doc_type] ?? g[0].doc_type} · {g.length} match{g.length === 1 ? "" : "es"}</span></h3>
          <ul className="hit-list">
            {g.map((h, i) => (
              <li key={i}><button className="hit" onClick={() => onOpen(h)}><span className="hit-page num">p. {h.page}</span><span className="hit-snip"><Snippet text={h.snippet} /></span></button></li>
            ))}
          </ul>
        </section>
      ))}
    </Drawer>
  );
}
