// D-018: drop a whole folder of company papers (or pick it) and every file is uploaded, read and sorted into a category
// by its name, its folder and its first pages. Only PDF, Word and Excel files are kept; the rest are listed as skipped.
// With a tender, every file is also gathered for that tender.
import { useRef, useState, type DragEvent } from "react";
import { api, ApiError } from "../api";

export const CATEGORY_LABEL: Record<string, string> = {
  registration: "Registration and tax", certifications: "Certificates", financial: "Financial statements", experience: "Work experience",
  oem: "OEM and partner", product: "Product documents", legal: "Declarations and legal", people: "People and CVs", other: "Other",
};
export const CATEGORY_ICON: Record<string, string> = {
  registration: "🏛", certifications: "🎖", financial: "₹", experience: "🗂", oem: "🤝", product: "📦", legal: "⚖", people: "👤", other: "📄",
};

const OK_EXT = /\.(pdf|docx|xlsx)$/i;
const MAX_MB = 100;
const PARALLEL = 3;

type Item = { path: string; file: File | null; state: "queued" | "sending" | "done" | "duplicate" | "skipped" | "failed"; note?: string; category?: string };

function relPath(f: File) {
  return (f as File & { webkitRelativePath?: string }).webkitRelativePath || f.name;
}

/** Walks a dropped folder (Chrome, Edge, Safari, Firefox all support webkitGetAsEntry). */
async function walk(entry: FileSystemEntry, prefix = ""): Promise<{ file: File; path: string }[]> {
  if (entry.isFile) {
    const file = await new Promise<File>((res, rej) => (entry as FileSystemFileEntry).file(res, rej));
    return [{ file, path: prefix + entry.name }];
  }
  const reader = (entry as FileSystemDirectoryEntry).createReader();
  const all: FileSystemEntry[] = [];
  // readEntries returns at most 100 at a time; keep reading until empty.
  for (;;) {
    const batch = await new Promise<FileSystemEntry[]>((res, rej) => reader.readEntries(res, rej));
    if (!batch.length) break;
    all.push(...batch);
  }
  const out: { file: File; path: string }[] = [];
  for (const e of all) out.push(...(await walk(e, `${prefix}${entry.name}/`)));
  return out;
}

export function FolderUpload({ tenderId, onDone, compact }: { tenderId?: string; onDone?: () => void; compact?: boolean }) {
  const [items, setItems] = useState<Item[]>([]);
  const [over, setOver] = useState(false);
  const [running, setRunning] = useState(false);
  const folderInput = useRef<HTMLInputElement>(null);
  const filesInput = useRef<HTMLInputElement>(null);

  async function start(found: { file: File; path: string }[]) {
    const list: Item[] = found
      .filter((x) => !x.path.split("/").some((p) => p.startsWith(".")))      // hidden files such as .DS_Store
      .map((x) => !OK_EXT.test(x.file.name) ? { path: x.path, file: null, state: "skipped", note: "Not PDF, Word or Excel" }
        : x.file.size > MAX_MB * 1024 * 1024 ? { path: x.path, file: null, state: "skipped", note: `Over ${MAX_MB} MB` }
          : { path: x.path, file: x.file, state: "queued" });
    if (!list.length) return;
    setItems(list);
    setRunning(true);
    const set = (i: number, patch: Partial<Item>) => setItems((cur) => cur.map((it, k) => (k === i ? { ...it, ...patch } : it)));
    let next = 0;
    const work = async () => {
      for (;;) {
        const i = next++;
        if (i >= list.length) return;
        const it = list[i];
        if (!it.file) continue;
        set(i, { state: "sending" });
        try {
          const r = await api.uploadLibrary(it.file, "company_document", undefined, { folder: it.path, tenderId });
          set(i, { state: r.duplicate ? "duplicate" : "done", category: r.category, note: r.duplicate ? "Already in the library" : undefined });
        } catch (e) {
          set(i, { state: "failed", note: e instanceof ApiError ? e.problem.title : String(e) });
        }
      }
    };
    await Promise.all(Array.from({ length: PARALLEL }, work));
    setRunning(false);
    onDone?.();
  }

  async function onDrop(e: DragEvent) {
    e.preventDefault();
    setOver(false);
    const entries = Array.from(e.dataTransfer.items ?? []).map((i) => i.webkitGetAsEntry?.()).filter(Boolean) as FileSystemEntry[];
    if (entries.length) {
      const found: { file: File; path: string }[] = [];
      for (const en of entries) found.push(...(await walk(en)));
      start(found);
    } else {
      start(Array.from(e.dataTransfer.files).map((f) => ({ file: f, path: f.name })));
    }
  }

  const n = (s: Item["state"]) => items.filter((i) => i.state === s).length;
  const total = items.filter((i) => i.file).length;
  const finished = n("done") + n("duplicate") + n("failed");
  const byCat = items.reduce<Record<string, number>>((m, i) => (i.category ? { ...m, [i.category]: (m[i.category] ?? 0) + 1 } : m), {});

  return (
    <div className={`folder-up${compact ? " compact" : ""}`}>
      <div className={`drop-zone${over ? " over" : ""}`} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={onDrop} data-testid="folder-drop">
        <span className="drop-icon" aria-hidden="true">📁</span>
        <div>
          <strong>Drop a whole folder here</strong>
          <span className="quiet-text small">Certificates, balance sheets, orders, CVs… sub-folders included. Each file is read and sorted for you.</span>
        </div>
        <div className="drop-actions">
          <button type="button" className="primary" onClick={() => folderInput.current?.click()} disabled={running}>Choose folder</button>
          <button type="button" onClick={() => filesInput.current?.click()} disabled={running}>Choose files</button>
        </div>
        <input ref={folderInput} type="file" hidden multiple aria-label="Upload a folder"
          {...({ webkitdirectory: "", directory: "" } as Record<string, string>)}
          onChange={(e) => { start(Array.from(e.target.files ?? []).map((f) => ({ file: f, path: relPath(f) }))); e.target.value = ""; }} />
        <input ref={filesInput} type="file" hidden multiple accept=".pdf,.docx,.xlsx" aria-label="Upload files"
          onChange={(e) => { start(Array.from(e.target.files ?? []).map((f) => ({ file: f, path: f.name }))); e.target.value = ""; }} />
      </div>

      {items.length > 0 && (
        <div className="up-report" aria-live="polite">
          <div className="up-head">
            <strong>{running ? `Uploading ${finished} of ${total}…` : `${n("done")} added${n("duplicate") ? `, ${n("duplicate")} already there` : ""}${n("failed") ? `, ${n("failed")} failed` : ""}${n("skipped") ? `, ${n("skipped")} skipped` : ""}`}</strong>
            {!running && <button type="button" className="quiet small-btn" onClick={() => setItems([])}>Clear</button>}
          </div>
          <div className="bar" aria-hidden="true"><span style={{ width: `${total ? (finished / total) * 100 : 0}%` }} /></div>
          {Object.keys(byCat).length > 0 && (
            <div className="chip-row">{Object.entries(byCat).map(([c, k]) => <span key={c} className="fchip static">{CATEGORY_ICON[c]} {CATEGORY_LABEL[c] ?? c} <span className="num">{k}</span></span>)}</div>
          )}
          <details className="disclose" open={items.length <= 12}>
            <summary>Each file</summary>
            <ul className="up-list">
              {items.map((it, i) => (
                <li key={i} className={`up-${it.state}`}>
                  <span className="up-state" aria-hidden="true">{it.state === "done" ? "✓" : it.state === "duplicate" ? "=" : it.state === "failed" ? "!" : it.state === "skipped" ? "–" : it.state === "sending" ? "↑" : "·"}</span>
                  <span className="up-path" title={it.path}>{it.path}</span>
                  <span className="up-note">{it.category ? CATEGORY_LABEL[it.category] ?? it.category : it.note ?? (it.state === "sending" ? "Sending…" : "Waiting")}</span>
                </li>
              ))}
            </ul>
          </details>
        </div>
      )}
    </div>
  );
}
