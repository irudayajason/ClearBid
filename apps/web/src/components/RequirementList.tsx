// Requirements found in the tender, grouped by document (in the order of the Documents panel), then by the top
// section they came from, with filters (redesign 17 Nov 2026).
// The review panel for the selected item opens directly under it, so the reader never loses their place.
// P4-03 (D-007): by default the list shows what the bidder must do. The buyer's own terms ("For information") and model
// suggestions with no obligation word and no confirming rule are one click away, never deleted.
// D-018: chips and a segmented control instead of drop-downs; long lists render 60 items at a time.
// 7 Dec 2026: each requirement is its own rounded card (tags on top, the text, then where it is and whether a person
// has checked it), and the review filter says plainly what it filters: whether a person has checked the item yet.
import { useEffect, useMemo, useState, type ReactNode } from "react";
import type { ExtractedRequirement } from "../contracts/generated";
import { Chips, SearchBox, Segmented } from "./ui";

const PAGE = 60;

export const CATEGORY_LABEL: Record<string, string> = {
  metadata: "Bid details", eligibility: "Eligibility", emd: "EMD", bom: "Bill of material", scope: "Scope", technical: "Technical",
  commercial: "Commercial", proof: "Proof", submission: "Submission", scoring: "Scoring", legal: "Legal", other: "Other",
};
export const MODALITY_LABEL: Record<string, string> = {
  mandatory: "Mandatory", preferred: "Preferred", informational: "For information", unknown: "Strength not stated", not_stated: "Not stated",
};
export const FOUND_LABEL: Record<string, string> = { "rules+model": "Rules and model", rules: "Rules", model: "Model only", gem_fields: "GeM fields" };
export function foundBy(r: ExtractedRequirement) {
  const f = r.found_by ?? [];
  if (f.includes("rules") && f.includes("model")) return "rules+model";
  return f[0] ?? (r.attribute?.startsWith("gem.") ? "gem_fields" : "rules");
}
/** Kept but not shown by default: the buyer's own terms, and model-only items whose strength nothing in the text states. */
export function isSecondary(r: ExtractedRequirement) {
  return r.modality === "informational" || (r.modality === "unknown" && foundBy(r) === "model");
}
export const STATUS_LABEL: Record<string, string> = { pending: "Not reviewed", approved: "Approved", corrected: "Corrected", rejected: "Rejected" };

function sectionOf(r: ExtractedRequirement) {
  if (r.subcategory === "gem_bid") return "GeM bid details";
  return r.subcategory?.split(" > ")[0]?.trim() || "Text outside any heading";
}

type Props = {
  items: ExtractedRequirement[];
  statusOf: (r: ExtractedRequirement) => string;
  docName: (versionId: string | undefined) => string;
  docOrder?: string[];
  selectedId: string | null;
  onSelect: (r: ExtractedRequirement) => void;
  renderSelected: (r: ExtractedRequirement) => ReactNode;
  presetCategory?: { category: string; at: number } | null;   // set from outside (overview chart); `at` re-applies the same one
};

export function RequirementList({ items, statusOf, docName, docOrder = [], selectedId, onSelect, renderSelected, presetCategory }: Props) {
  const [category, setCategory] = useState(presetCategory?.category ?? "all");
  useEffect(() => { if (presetCategory) setCategory(presetCategory.category); }, [presetCategory]);
  const [review, setReview] = useState<"all" | "pending" | "done">("all");
  const [mustOnly, setMustOnly] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [source, setSource] = useState("all");
  const [showAll, setShowAll] = useState(false);
  const [limit, setLimit] = useState(PAGE);
  const hidden = useMemo(() => items.filter(isSecondary).length, [items]);
  const base = useMemo(() => (showAll ? items : items.filter((r) => !isSecondary(r) || r.requirement_id === selectedId)), [items, showAll, selectedId]);

  const categories = useMemo(() => Array.from(new Set(base.map((r) => r.category))).sort(), [base]);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return base.filter((r) => (category === "all" || r.category === category)
      && (review === "all" || (review === "pending") === (statusOf(r) === "pending"))
      && (!mustOnly.includes("must") || r.modality === "mandatory")
      && (!mustOnly.includes("reject") || r.disqualifying)
      && (!mustOnly.includes("amended") || !!r.amended_by?.length)
      && (source === "all" || foundBy(r) === source)
      && (!q || r.text.toLowerCase().includes(q) || (r.subcategory ?? "").toLowerCase().includes(q)));
  }, [base, category, review, mustOnly, query, statusOf, source]);
  useEffect(() => { setLimit(PAGE); }, [category, review, mustOnly, query, source, showAll]);
  const sources = useMemo(() => Array.from(new Set(base.map(foundBy))), [base]);
  const groups = useMemo(() => {
    const rank = (r: ExtractedRequirement) => {
      const i = docOrder.indexOf(r.sources[0]?.document_version_id ?? "");
      return i < 0 ? docOrder.length : i;
    };
    const all = [...shown].sort((a, b) => rank(a) - rank(b) || (a.order_key ?? "").localeCompare(b.order_key ?? ""));
    const sel = all.findIndex((r) => r.requirement_id === selectedId);
    const sorted = all.slice(0, Math.max(limit, sel + 1));
    const m = new Map<string, { doc: string; section: string; items: ExtractedRequirement[] }>();
    for (const r of sorted) {
      const doc = r.sources[0]?.document_version_id ?? "";
      const key = `${doc}|${sectionOf(r)}`;
      if (!m.has(key)) m.set(key, { doc, section: sectionOf(r), items: [] });
      m.get(key)!.items.push(r);
    }
    return Array.from(m.values());
  }, [shown, docOrder, limit, selectedId]);

  return (
    <div className="reqs">
      <div className="filters">
        <SearchBox value={query} onChange={setQuery} label="Search requirements" placeholder="Words in the requirement or section" />
        <div className="filter-line">
          <div className="seg-labelled" title="Every item is found by rules or AI. A person approves, corrects or rejects it; until then it is not checked.">
            <span className="seg-caption">Checked by a person</span>
            <Segmented label="Checked by a person" size="sm" value={review} onChange={setReview} options={[
              { value: "all", label: "All", count: base.length },
              { value: "pending", label: "Not yet", count: base.filter((r) => statusOf(r) === "pending").length },
              { value: "done", label: "Checked", count: base.filter((r) => statusOf(r) !== "pending").length }]} />
          </div>
          <Chips label="Only" value={mustOnly} onChange={setMustOnly} items={[
            { value: "must", label: "Mandatory", count: base.filter((r) => r.modality === "mandatory").length },
            { value: "reject", label: "May reject the bid", count: base.filter((r) => r.disqualifying).length, tone: "hot" },
            ...(base.some((r) => r.amended_by?.length) ? [{ value: "amended", label: "Changed by a corrigendum", count: base.filter((r) => !!r.amended_by?.length).length }] : [])]} />
        </div>
        <Chips label="Category" single value={category === "all" ? [] : [category]} onChange={(v) => setCategory(v[0] ?? "all")}
          items={categories.map((c) => ({ value: c, label: CATEGORY_LABEL[c] ?? c, count: base.filter((r) => r.category === c).length }))} />
        {sources.length > 1 && (
          <Chips label="Found by" single value={source === "all" ? [] : [source]} onChange={(v) => setSource(v[0] ?? "all")}
            items={sources.map((x) => ({ value: x, label: `Found by ${(FOUND_LABEL[x] ?? x).toLowerCase()}`, count: base.filter((r) => foundBy(r) === x).length }))} />
        )}
        <p className="quiet-text small result-count"><span className="num">{shown.length.toLocaleString("en-IN")}</span> shown</p>
      </div>
      {hidden > 0 && (
        <p className="hidden-note quiet-text small">
          {showAll ? <>Showing everything, including <span className="num">{hidden}</span> buyer terms and unconfirmed model suggestions. </>
            : <><span className="num">{hidden}</span> buyer terms and unconfirmed model suggestions are hidden. </>}
          <button className="link-btn" onClick={() => setShowAll((v) => !v)}>{showAll ? "Hide them" : "Show them"}</button>
        </p>
      )}
      {shown.length === 0 && <p className="quiet-text">{items.length ? "Nothing matches these filters." : "No requirements yet. They appear when the documents have been read."}</p>}
      {groups.map(({ doc, section, items: rs }, i) => (
        <section key={`${doc}|${section}`} className="req-group">
          {(i === 0 || groups[i - 1].doc !== doc) && <h3 className="doc-title">{docName(doc) || "Other documents"}</h3>}
          <h4 className="group-title">{section} <span className="num">{rs.length}</span></h4>
          <ul>
            {rs.map((r) => {
              const src = r.sources[0];
              const status = statusOf(r);
              const open = r.requirement_id === selectedId;
              return (
                <li key={r.requirement_id} className={`req req-card m-${r.modality}${r.disqualifying ? " reject" : ""}${open ? " open" : ""}`}>
                  <button className="req-head" onClick={() => onSelect(r)} aria-expanded={open}>
                    <span className="req-tags">
                      <span className={`tag mod-tag mod-${r.modality}`}>{MODALITY_LABEL[r.modality] ?? r.modality}</span>
                      {r.disqualifying && <span className="tag tag-stop">May reject the bid</span>}
                      <span className="tag">{CATEGORY_LABEL[r.category] ?? r.category}</span>
                      {!!r.amended_by?.length && <span className="tag tag-warn" title="A corrigendum changes this item">Amended</span>}
                      {r.found_by?.includes("model") && <span className="tag tag-quiet">{FOUND_LABEL[foundBy(r)]}</span>}
                    </span>
                    <span className="req-text">{r.text}</span>
                    <span className="req-foot">
                      {src ? <span className="req-src">{docName(src.document_version_id)}, p. <span className="num">{src.page}</span></span> : <span />}
                      <span className={`st-pill st-${status}`}>{STATUS_LABEL[status] ?? status}</span>
                    </span>
                  </button>
                  {open && <div className="req-body">{renderSelected(r)}</div>}
                </li>
              );
            })}
          </ul>
        </section>
      ))}
      {shown.length > limit && (
        <button className="more-btn" onClick={() => setLimit((l) => l + PAGE * 2)}>
          Show more <span className="quiet-text small">({(shown.length - limit).toLocaleString("en-IN")} left)</span></button>
      )}
    </div>
  );
}
