// Bid checklist (P4-03, D-007; FR-31 and FR-32). What the bid must contain, read by rules from the tender's own tables:
// the documents to submit (with the form or annexure each one uses), the proof for each eligibility criterion, and the
// money (EMD, performance guarantee). Each line opens its source; people tick it off in one click and say who owns it.
import { useMemo, useState } from "react";
import { Segmented } from "./ui";
import type { ChecklistPatch, ChecklistStatus } from "../api/client";
import type { ChecklistItem, EvidenceReference } from "../contracts/generated";

export const GROUP_LABEL: Record<string, string> = {
  bid_documents: "Documents the bid must contain",
  eligibility_proof: "Proof for each eligibility criterion",
  money: "Money: EMD and performance guarantee",
};
const GROUP_ORDER = ["bid_documents", "eligibility_proof", "money"];
export const CHECK_STATUS: Record<string, string> = { pending: "To do", in_progress: "In progress", done: "Done", not_applicable: "Not applicable" };

export function checklistProgress(items: ChecklistItem[]) {
  const counted = items.filter((i) => i.status !== "not_applicable");
  return { done: counted.filter((i) => i.status === "done").length, total: counted.length };
}

const key = (s: string) => s.toLowerCase().replace(/\W+/g, " ").trim();

type Props = {
  items: ChecklistItem[];
  docName: (versionId: string) => string;
  canEdit: boolean;
  onShow: (source: EvidenceReference) => void;
  onUpdate: (id: string, patch: ChecklistPatch) => Promise<void>;
};

export function ChecklistPanel({ items, docName, canEdit, onShow, onUpdate }: Props) {
  const [show, setShow] = useState<"all" | "open" | "done">("all");
  const { done, total } = checklistProgress(items);
  const twice = useMemo(() => {
    const n: Record<string, number> = {};
    for (const i of items) n[key(i.name)] = (n[key(i.name)] ?? 0) + 1;
    return n;
  }, [items]);
  const visible = items.filter((i) => show === "all" || (show === "done" ? i.status === "done" || i.status === "not_applicable"
    : i.status === "pending" || i.status === "in_progress"));
  const groups = GROUP_ORDER.map((g) => ({ g, rows: visible.filter((i) => i.group === g), all: items.filter((i) => i.group === g) }))
    .filter((x) => x.all.length);

  if (!items.length) {
    return (
      <div className="checklist">
        <h2>Bid checklist</h2>
        <p className="quiet-text">No checklist yet. It is read from the tender's submission and eligibility tables when a document is
          read, or checked with the model, with this version of the reader.</p>
      </div>
    );
  }

  return (
    <div className="checklist">
      <div className="checklist-head">
        <div>
          <h2>Bid checklist</h2>
          <p className="quiet-text">What the bid must contain, read from the tender's own tables by fixed rules. Every line opens
            the page it came from. Check the names against the document before you rely on them.</p>
        </div>
        <div className="progress" aria-label="Checklist progress">
          <p><span className="num big">{done}</span> of <span className="num">{total}</span> done</p>
          <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={total} aria-valuenow={done}>
            <span style={{ width: `${total ? (done / total) * 100 : 0}%` }} />
          </div>
        </div>
      </div>
      <div className="seg" role="radiogroup" aria-label="Show">
        {(["all", "open", "done"] as const).map((s) => (
          <button key={s} role="radio" aria-checked={show === s} className={show === s ? "on" : ""} onClick={() => setShow(s)}>
            {s === "all" ? "Everything" : s === "open" ? "Still to do" : "Done"}
          </button>
        ))}
      </div>
      {groups.map(({ g, rows, all }) => {
        const p = checklistProgress(all);
        return (
          <section key={g} className="check-group">
            <h3>{GROUP_LABEL[g] ?? g} <span className="quiet-text num">{p.done}/{p.total}</span></h3>
            {rows.length === 0 ? <p className="quiet-text small">Nothing here for this filter.</p> : (
              <ul>
                {rows.map((i) => <Row key={i.checklist_item_id} i={i} twice={(twice[key(i.name)] ?? 0) > 1} docName={docName}
                  canEdit={canEdit} onShow={onShow} onUpdate={onUpdate} />)}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}

function Row({ i, twice, docName, canEdit, onShow, onUpdate }: { i: ChecklistItem; twice: boolean; docName: (v: string) => string;
  canEdit: boolean; onShow: (s: EvidenceReference) => void; onUpdate: (id: string, patch: ChecklistPatch) => Promise<void> }) {
  const [owner, setOwner] = useState(i.owner ?? "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const src = i.sources[0];

  async function save(patch: ChecklistPatch) {
    setBusy(true);
    setErr(null);
    try {
      await onUpdate(i.checklist_item_id, { ...patch, row_version: i.row_version });
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  const saveOwner = () => { if ((i.owner ?? "") !== owner.trim()) save({ owner: owner.trim() || null }); };

  return (
    <li className={`check-row cs-${i.status}`} data-testid="checklist-item">
      <label className="tick" title={canEdit ? "Mark done" : undefined}>
        <input type="checkbox" checked={i.status === "done"} disabled={!canEdit || busy}
          onChange={(e) => save({ status: e.target.checked ? "done" : "pending" })} aria-label={`Done: ${i.name}`} />
      </label>
      <span className="serial num">{i.serial ?? ""}</span>
      <div className="check-name">
        <span className="name">{i.name}</span>
        <span className="check-meta">
          {i.form_ref && <span className="form-ref">{i.group === "money" ? i.form_ref : `Form: ${i.form_ref}`}</span>}
          {twice && <span className="twice">Listed twice</span>}
          {src && <span>{docName(src.document_version_id)}, p. <span className="num">{src.page}</span></span>}
        </span>
        {i.for_requirement && <span className="for-req">For: {i.for_requirement}</span>}
        {err && <span className="error small">{err}</span>}
      </div>
      <div className="check-edit">
        {canEdit ? (
          <>
            <input className="owner" value={owner} placeholder="Owner" aria-label={`Owner of ${i.name}`} maxLength={100}
              onChange={(e) => setOwner(e.target.value)} onBlur={saveOwner} onKeyDown={(e) => { if (e.key === "Enter") saveOwner(); }} />
            <Segmented label={`Status of ${i.name}`} size="sm" value={i.status as ChecklistStatus} onChange={(v) => { if (!busy) save({ status: v }); }}
              options={(Object.keys(CHECK_STATUS) as ChecklistStatus[]).map((v) => ({ value: v, label: v === "not_applicable" ? "N/A" : CHECK_STATUS[v] }))} />
          </>
        ) : (
          <span className="quiet-text small">{CHECK_STATUS[i.status]}{i.owner ? ` · ${i.owner}` : ""}</span>
        )}
        {src && <button className="quiet" onClick={() => onShow(src)}>Show in document</button>}
      </div>
    </li>
  );
}
