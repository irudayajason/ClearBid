// Corrigenda and new document versions (P4-04, D-010, FR-22). Each amendment shows the existing and the amended text,
// the corrigendum page it was read from, and the requirements it touches with why they were linked. Nothing is
// rewritten: a reviewer reads each one and marks it read. A date change can move the tender's date in one click
// (audited, with the old date kept). Below: for every document with more than one version, what changed.
import { useEffect, useState } from "react";
import type { AmendmentPatch, VersionChanges } from "../api/client";
import type { Amendment, DocumentMetadata, EvidenceReference, ExtractedRequirement } from "../contracts/generated";
import { fmtDate } from "../pages/Tenders";

const BASIS: Record<string, string> = {
  text: "Same existing text", clause: "Same clause number", page_text: "Same page, similar text", page: "On the referenced page",
};
const FIELD: Record<string, string> = { submission_at: "submission date", opening_at: "opening date", prebid_at: "pre-bid date" };

type Props = {
  amendments: Amendment[];
  reqs: ExtractedRequirement[];
  docs: DocumentMetadata[];
  docName: (versionId: string) => string;
  canAck: boolean;
  onShow: (s: EvidenceReference) => void;
  onItem: (r: ExtractedRequirement) => void;
  onAck: (id: string, patch: AmendmentPatch) => Promise<void>;
  loadChanges: (versionId: string) => Promise<VersionChanges | null>;
};

export function ChangesPanel({ amendments, reqs, docs, docName, canAck, onShow, onItem, onAck, loadChanges }: Props) {
  const byId = Object.fromEntries(reqs.map((r) => [r.requirement_id, r]));
  const open = amendments.filter((a) => a.status === "open").length;
  const versioned = docs.filter((d) => d.version_no > 1);
  return (
    <div className="changes">
      <div className="conflicts-head">
        <div>
          <h2>Corrigenda and new versions</h2>
          <p className="quiet-text">
            Amendments read from corrigenda and addenda, linked to the requirements they touch. The original items are kept as
            they were; read each amendment against them and mark it read.
          </p>
        </div>
        {amendments.length > 0 && <p className="num">{open} of {amendments.length} not yet read</p>}
      </div>
      {amendments.length === 0 ? (
        <p className="calm">No amendments. Upload a corrigendum or addendum as "Corrigendum or addendum" and it is read like any other document.</p>
      ) : (
        <ol className="conflict-list">
          {amendments.map((a) => (
            <AmendmentCard key={a.amendment_id} a={a} byId={byId} docName={docName} canAck={canAck} onShow={onShow} onItem={onItem} onAck={onAck} />
          ))}
        </ol>
      )}
      {versioned.length > 0 && (
        <section className="checks">
          <h3>New versions of documents</h3>
          {versioned.map((d) => <VersionDiff key={d.document_version_id} doc={d} load={loadChanges} byId={byId} onItem={onItem} />)}
        </section>
      )}
    </div>
  );
}

function AmendmentCard({ a, byId, docName, canAck, onShow, onItem, onAck }: { a: Amendment; byId: Record<string, ExtractedRequirement>;
  docName: (v: string) => string; canAck: boolean; onShow: (s: EvidenceReference) => void; onItem: (r: ExtractedRequirement) => void;
  onAck: (id: string, patch: AmendmentPatch) => Promise<void> }) {
  const [note, setNote] = useState(a.note ?? "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const src = a.sources[0];
  const strong = (a.affected ?? []).filter((l) => l.basis !== "page");
  const weak = (a.affected ?? []).filter((l) => l.basis === "page");
  const field = a.normalized?.field ?? null;
  async function save(patch: AmendmentPatch) {
    setBusy(true);
    setErr(null);
    try {
      await onAck(a.amendment_id, { note: note.trim() || null, row_version: a.row_version, ...patch });
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  const ref = [a.refers_to.clause && `clause ${a.refers_to.clause}`, a.refers_to.page && `page ${a.refers_to.page}`].filter(Boolean).join(", ");
  return (
    <li className={`conflict st-c-${a.status === "open" ? "open" : "resolved"}`} data-testid="amendment">
      <div className="conflict-title">
        <h3>{a.kind === "date_change" ? `New ${FIELD[field ?? ""] ?? "date"}` : `Amendment${a.serial ? ` ${a.serial}` : ""}`}{ref && <span className="quiet-text"> · {ref}</span>}</h3>
        <span className={`cstatus cs-${a.status === "open" ? "open" : "resolved"}`}>{a.status === "open" ? "Not read" : "Read"}</span>
      </div>
      <table className="values">
        <tbody>
          {a.existing_text && <tr><th scope="row">Was</th><td><span className="quote-line">“{a.existing_text}”</span></td><td /></tr>}
          <tr>
            <th scope="row">Now</th>
            <td><strong>“{a.amended_text}”</strong>
              {a.kind === "date_change" && a.normalized && <span className="quote-line num">Read as {fmtDate(String(a.normalized.value))} IST</span>}</td>
            <td className="right">{src && <button className="quiet" onClick={() => onShow(src)}>{docName(src.document_version_id)}, p. {src.page}</button>}</td>
          </tr>
        </tbody>
      </table>
      {strong.length > 0 ? (
        <div className="affected">
          <h4>Requirements it touches</h4>
          <ul>
            {strong.map((l) => byId[l.requirement_id] && (
              <li key={l.requirement_id}>
                <button className="linklike" onClick={() => onItem(byId[l.requirement_id])}>{byId[l.requirement_id].text.slice(0, 180)}</button>
                <span className="quiet-text small"> · {BASIS[l.basis]}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : a.kind !== "date_change" && <p className="quiet-text small">No requirement was linked to it. Find the clause yourself before relying on the original text.</p>}
      {weak.length > 0 && <p className="quiet-text small">{weak.length} other requirement(s) sit on the referenced page.</p>}
      {canAck && (
        <div className="resolve">
          <label className="field grow"><span>Note</span>
            <input value={note} onChange={(e) => setNote(e.target.value)} aria-label="Amendment note" placeholder="What you did about it" />
          </label>
          {a.status === "open" ? (
            <>
              <button className="primary" disabled={busy} onClick={() => save({ status: "acknowledged" })}>Mark read</button>
              {a.kind === "date_change" && field && (
                <button disabled={busy} onClick={() => save({ status: "acknowledged", apply_date: true })}
                  title="Moves the tender's date to the new one; the old date stays in the history">Mark read and use this date</button>
              )}
            </>
          ) : <button disabled={busy} onClick={() => save({ status: "open" })}>Mark not read</button>}
          {err && <p className="error small">{err}</p>}
        </div>
      )}
    </li>
  );
}

function VersionDiff({ doc, load, byId, onItem }: { doc: DocumentMetadata; load: (v: string) => Promise<VersionChanges | null>;
  byId: Record<string, ExtractedRequirement>; onItem: (r: ExtractedRequirement) => void }) {
  const [d, setD] = useState<VersionChanges | null | undefined>(undefined);
  useEffect(() => { load(doc.document_version_id).then(setD).catch(() => setD(null)); }, [doc.document_version_id, load]);
  if (d === undefined) return <p className="quiet-text small">Comparing {doc.filename}…</p>;
  if (d === null) return null;
  const item = (x: { requirement_id: string; text: string; page: number | null }) =>
    byId[x.requirement_id] ? <button className="linklike" onClick={() => onItem(byId[x.requirement_id])}>{x.text.slice(0, 160)}</button> : <span>{x.text.slice(0, 160)}</span>;
  return (
    <div className="version-diff" data-testid="version-diff">
      <h4>{doc.filename}, version {doc.version_no}: <span className="num">{d.counts.changed}</span> changed, <span className="num">{d.counts.added}</span> new,{" "}
        <span className="num">{d.counts.removed}</span> removed, <span className="num">{d.unchanged}</span> unchanged</h4>
      {d.changed.length > 0 && <ul className="diff-list">{d.changed.map((c) => (
        <li key={c.after.requirement_id}><span className="quiet-text small">Was:</span> {c.before.text.slice(0, 160)}
          {c.before.review_status !== "pending" && <span className="mod-mandatory small"> (was reviewed; review again)</span>}
          <br /><span className="quiet-text small">Now:</span> {item(c.after)}</li>))}</ul>}
      {d.added.length > 0 && <ul className="diff-list">{d.added.map((x) => <li key={x.requirement_id}><span className="quiet-text small">New:</span> {item(x)}</li>)}</ul>}
      {d.removed.length > 0 && <ul className="diff-list">{d.removed.map((x) => <li key={x.requirement_id}><span className="quiet-text small">Removed:</span> {x.text.slice(0, 160)}</li>)}</ul>}
    </div>
  );
}
