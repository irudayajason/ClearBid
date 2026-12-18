// Tender overview (P4-02 dashboard). One screen a bid manager can read in a minute: the bid's key facts, what the
// documents disagree about, how much there is to do, where the requirements sit, what could get the bid rejected
// and which documents to prepare. Every number and fact opens the item or page it came from.
import type { ConflictCheck } from "../api/client";
import type { ChecklistItem, ConflictRecord, ExtractedRequirement } from "../contracts/generated";
import { CategoryBars } from "./CategoryBars";
import { checklistProgress, GROUP_LABEL } from "./ChecklistPanel";
import { conflictLabel } from "./ConflictsPanel";
import { gemFacts } from "./facts";
import { CATEGORY_LABEL, FOUND_LABEL, foundBy, isSecondary } from "./RequirementList";

type Props = {
  reqs: ExtractedRequirement[];
  conflicts: ConflictRecord[];
  checks: ConflictCheck[];
  statusOf: (r: ExtractedRequirement) => string;
  docName: (versionId: string | undefined) => string;
  onItem: (r: ExtractedRequirement) => void;
  onCategory: (category: string) => void;
  onConflicts: () => void;
  checklist?: ChecklistItem[];
  onChecklist?: () => void;
};

export function TenderOverview({ reqs, conflicts, checks, statusOf, docName, onItem, onCategory, onConflicts, checklist = [], onChecklist }: Props) {
  const facts = gemFacts(reqs);
  const all = reqs.filter((r) => !r.attribute?.startsWith("gem."));
  const items = all.filter((r) => !isSecondary(r));                // what the bidder must do (D-007)
  const secondary = all.length - items.length;
  const cl = checklistProgress(checklist);
  const reviewed = reqs.filter((r) => statusOf(r) !== "pending").length;
  const mandatory = items.filter((r) => r.modality === "mandatory").length;
  const risks = all.filter((r) => r.disqualifying);            // "the Bank may reject…" counts even as a buyer term
  const cats: Record<string, number> = {};
  for (const r of items) cats[r.category] = (cats[r.category] ?? 0) + 1;
  const found: Record<string, number> = {};
  for (const r of items) found[foundBy(r)] = (found[foundBy(r)] ?? 0) + 1;
  const proofs = new Map<string, { name: string; n: number; first: ExtractedRequirement }>();
  for (const r of items) for (const p of r.proof_required ?? []) {
    const k = p.toLowerCase().replace(/\s+/g, " ").trim();
    const e = proofs.get(k);
    if (e) e.n += 1; else proofs.set(k, { name: p, n: 1, first: r });
  }
  const proofList = [...proofs.values()].sort((a, b) => b.n - a.n).slice(0, 14);
  const open = conflicts.filter((c) => c.status === "open");
  const agree = checks.filter((k) => k.found > 0 && !k.differ).length;

  return (
    <div className="overview">
      <section className="ov-card ov-facts">
        <h2>Key facts</h2>
        {facts.length === 0 ? <p className="quiet-text">Key facts are read from the GeM bid document. Add it to see them here.</p> : (
          <>
            <p className="quiet-text small">From the GeM bid. Click a value to see it on the page.</p>
            <dl className="fact-list">
              {facts.map((f) => (
                <div key={f.key}>
                  <dt>{f.label}</dt>
                  <dd><button className="link-btn num" onClick={() => onItem(f.item)}>{f.value}</button></dd>
                </div>
              ))}
            </dl>
          </>
        )}
      </section>

      <section className={`ov-card ov-conflicts${open.some((c) => c.severity === "critical") ? " has-critical" : ""}`}>
        <div className="ov-head">
          <h2>Conflicts between documents</h2>
          <button className="quiet" onClick={onConflicts}>Open all</button>
        </div>
        {checks.length > 0 && (
          <p className="quiet-text small">
            <span className="num">{checks.length}</span> facts compared: <span className="num">{agree}</span> agree,{" "}
            <span className="num">{checks.filter((k) => k.differ).length}</span> differ, <span className="num">{checks.filter((k) => !k.found).length}</span> not stated elsewhere.
          </p>
        )}
        {conflicts.length === 0 ? (
          <p className="calm">{checks.length ? "The documents agree on every fact that appears in more than one of them." : "Not checked yet."}</p>
        ) : (
          <ul className="ov-conflict-list">
            {conflicts.slice(0, 4).map((c) => (
              <li key={c.conflict_id}>
                <button className="ov-conflict" onClick={onConflicts}>
                  <span className={`sev sev-${c.severity}`}>{c.severity === "critical" ? "Critical" : c.severity === "major" ? "Major" : "Minor"}</span>
                  <span className="ov-c-title">{conflictLabel(c.attribute)}</span>
                  <span className="ov-c-values">
                    {c.values.map((v, i) => (
                      <span key={i}>{docName(v.source.document_version_id)} p. <span className="num">{v.source.page}</span>: <strong>{String(v.value)}</strong></span>
                    ))}
                  </span>
                  {c.status !== "open" && <span className="quiet-text small">{c.status === "raised_prebid" ? "Raised as a pre-bid query" : "Resolved"}</span>}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="ov-card ov-glance">
        <h2>Requirements</h2>
        <div className="mini-stats">
          <button className="mini" onClick={() => onCategory("all")}><span className="num">{items.length.toLocaleString("en-IN")}</span>found</button>
          <div className="mini"><span className="num">{mandatory.toLocaleString("en-IN")}</span>mandatory</div>
          <div className={`mini${risks.length ? " mini-stop" : ""}`}><span className="num">{risks.length.toLocaleString("en-IN")}</span>may reject the bid</div>
          <div className="mini"><span className="num">{reqs.length ? Math.round((reviewed / reqs.length) * 100) : 0}%</span>reviewed</div>
        </div>
        <p className="quiet-text small found-line">
          Found by {Object.entries(found).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${FOUND_LABEL[k] ?? k} ${n.toLocaleString("en-IN")}`).join(" · ")}.
          {secondary > 0 && <> Not counted: {secondary.toLocaleString("en-IN")} buyer terms and unconfirmed model suggestions.</>}
          {" "}Every item is a candidate until a person reviews it.
        </p>
        <h3>By category</h3>
        <CategoryBars counts={cats} labels={CATEGORY_LABEL} onPick={onCategory} />
      </section>

      <section className="ov-card ov-risks">
        <h2>Could get the bid rejected</h2>
        {risks.length === 0 ? <p className="quiet-text">No item says the bid will be rejected if it is not met.</p> : (
          <>
            <p className="quiet-text small">Items whose own words say a bid can be rejected or disqualified. Check each one.</p>
            <ul className="risk-list">
              {risks.slice(0, 8).map((r) => (
                <li key={r.requirement_id}>
                  <button className="link-btn" onClick={() => onItem(r)}>{r.text.length > 150 ? `${r.text.slice(0, 150)}…` : r.text}</button>
                  <span className="quiet-text small">{docName(r.sources[0]?.document_version_id)}, p. {r.sources[0]?.page}</span>
                </li>
              ))}
            </ul>
            {risks.length > 8 && <p className="quiet-text small">and {risks.length - 8} more in the Requirements tab.</p>}
          </>
        )}
      </section>

      {checklist.length > 0 ? (
        <section className="ov-card ov-proofs">
          <div className="ov-head">
            <h2>Bid checklist</h2>
            {onChecklist && <button className="quiet" onClick={onChecklist}>Open checklist</button>}
          </div>
          <p><span className="num big">{cl.done}</span> of <span className="num">{cl.total}</span> done</p>
          <div className="bar" role="progressbar" aria-label="Checklist progress" aria-valuemin={0} aria-valuemax={cl.total} aria-valuenow={cl.done}>
            <span style={{ width: `${cl.total ? (cl.done / cl.total) * 100 : 0}%` }} />
          </div>
          <ul className="proof-list">
            {Object.keys(GROUP_LABEL).map((g) => {
              const p = checklistProgress(checklist.filter((c) => c.group === g));
              return p.total > 0 && <li key={g}><span>{GROUP_LABEL[g]}</span><span className="num quiet-text">{p.done}/{p.total}</span></li>;
            })}
          </ul>
        </section>
      ) : (
      <section className="ov-card ov-proofs">
        <h2>Documents to attach</h2>
        {proofList.length === 0 ? <p className="quiet-text">No proof documents named yet. They appear after a document is checked with the model.</p> : (
          <>
            <p className="quiet-text small">Named in the tender as proof. The number is how many requirements ask for it.</p>
            <ul className="proof-list">
              {proofList.map((p) => (
                <li key={p.name}>
                  <button className="link-btn" onClick={() => onItem(p.first)}>{p.name}</button>
                  <span className="num quiet-text">{p.n}</span>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
      )}
    </div>
  );
}
