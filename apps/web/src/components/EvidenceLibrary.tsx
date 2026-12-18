// Evidence library (P5, D-012, FR-26): products, and the company and product documents that support compliance.
// Uploaded PDFs are read by the worker and indexed; search finds a phrase in any of them with its page. Compliance
// mapping on a tender looks for evidence only in these documents.
// D-018: drop a whole folder; each file is sorted into a category (tiles to filter), with expiry dates found in the text.
// One search box filters by name and, with two or more letters, also searches inside every page.
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError, type Me } from "../api";
import type { LibraryDocument, Product, SearchHit } from "../api/client";
import { CATEGORY_ICON, CATEGORY_LABEL, FolderUpload } from "./FolderUpload";
import { ExpiryBadge } from "./TenderLibraryPanel";
import { SearchBox } from "./ui";

export function EvidenceLibrary({ me }: { me: Me }) {
  const [docs, setDocs] = useState<LibraryDocument[] | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState<string | null>(null);
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const canEdit = me.permissions.includes("company.manage");
  const load = useCallback(async () => {
    try {
      const [d, p] = await Promise.all([api.libraryDocuments(), api.products()]);
      setDocs(d);
      setProducts(p);
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }, []);
  useEffect(() => { load(); }, [load]);
  const reading = (docs ?? []).some((d) => !d.parsed && d.mime_type === "application/pdf");
  useEffect(() => {
    if (!reading) return;
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [reading, load]);
  useEffect(() => {
    const t = q.trim();
    if (t.length < 2) { setHits(null); return; }
    const h = setTimeout(() => api.searchLibrary(t).then(setHits).catch(() => setHits([])), 300);
    return () => clearTimeout(h);
  }, [q]);

  async function recategorise(vid: string, category: string) {
    try {
      await api.setCategory(vid, category);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.problem.title : String(e));
    }
  }

  const counts = (docs ?? []).reduce<Record<string, number>>((m, d) => ({ ...m, [d.category ?? "other"]: (m[d.category ?? "other"] ?? 0) + 1 }), {});
  const expired = (docs ?? []).filter((d) => d.valid_to && d.valid_to < new Date().toISOString().slice(0, 10)).length;
  const shown = useMemo(() => {
    const t = q.trim().toLowerCase();
    return (docs ?? []).filter((d) => (!cat || (d.category ?? "other") === cat)
      && (!t || `${d.filename} ${d.folder ?? ""}`.toLowerCase().includes(t)));
  }, [docs, q, cat]);
  const productName = (id: string | null) => products.find((p) => p.product_id === id)?.name ?? null;

  return (
    <section className="library">
      <h2>Evidence library</h2>
      <p className="quiet-text small">Certificates, balance sheets, orders, datasheets. Compliance on a tender is checked only against these documents.</p>
      {error && <p className="error">{error}</p>}
      {canEdit && <FolderUpload onDone={load} />}

      {docs && docs.length > 0 && (
        <>
          <div className="cat-tiles" role="group" aria-label="Kinds of document">
            <button type="button" className={`cat-tile${cat === null ? " on" : ""}`} aria-pressed={cat === null} onClick={() => setCat(null)}>
              <span className="cat-ico" aria-hidden="true">∑</span><strong className="num">{docs.length}</strong><span>All papers</span></button>
            {Object.keys(CATEGORY_LABEL).filter((c) => counts[c]).map((c) => (
              <button key={c} type="button" className={`cat-tile${cat === c ? " on" : ""}`} aria-pressed={cat === c} onClick={() => setCat(cat === c ? null : c)}>
                <span className="cat-ico" aria-hidden="true">{CATEGORY_ICON[c]}</span><strong className="num">{counts[c]}</strong><span>{CATEGORY_LABEL[c]}</span></button>
            ))}
          </div>
          {expired > 0 && <p className="alert">{expired} document(s) look expired. Renew them before they are used in a bid.</p>}
          <SearchBox value={q} onChange={setQ} label="Search the library" placeholder="File name, folder, or words inside, e.g. single sign-on" />
        </>
      )}

      {hits && hits.length > 0 && (
        <div className="hit-group">
          <h3>Inside the pages <span className="quiet-text small">{hits.length} match{hits.length === 1 ? "" : "es"}</span></h3>
          <ul className="hit-list">
            {hits.map((h, i) => (
              <li key={i}>
                <a className="hit" href={`${api.contentUrl(h.document_version_id) ?? "#"}#page=${h.page}`} target="_blank" rel="noreferrer">
                  <span className="hit-page num">p. {h.page}</span>
                  <span className="hit-snip"><strong>{h.filename}</strong>{" "}
                    {/* ts_headline marks matches with <b>; the text is rendered as text, the marks as highlights */}
                    {h.snippet.split(/(<b>.*?<\/b>)/).map((part, k) => part.startsWith("<b>") ? <mark key={k}>{part.slice(3, -4)}</mark> : <span key={k}>{part}</span>)}</span>
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}

      {docs === null ? <p className="quiet-text">Loading…</p> : docs.length === 0 ? <p className="empty">No documents yet. Drop the company&apos;s folder above.</p>
        : shown.length === 0 ? <p className="quiet-text">No file name matches{hits?.length ? "; see the matches inside the pages above" : ""}.</p> : (
          <ul className="file-rows" data-testid="library-docs">
            {shown.map((d) => (
              <li key={d.document_version_id}>
                <span className="cat-ico sm" aria-hidden="true" title={CATEGORY_LABEL[d.category ?? "other"]}>{CATEGORY_ICON[d.category ?? "other"]}</span>
                <span className="file-main">
                  <a href={api.contentUrl(d.document_version_id) ?? "#"} target="_blank" rel="noreferrer" className="file-name">{d.filename}</a>
                  <span className="quiet-text small">
                    {[productName(d.product_id), d.folder, d.parsed ? `${d.passages} passages` : d.mime_type === "application/pdf" ? "Being read…" : "Kept, not indexed",
                      d.tender_ids?.length ? `in ${d.tender_ids.length} bid${d.tender_ids.length === 1 ? "" : "s"}` : null].filter(Boolean).join(" · ")}
                  </span>
                </span>
                <ExpiryBadge validTo={d.valid_to} />
                {canEdit ? (
                  <select className="cat-select" value={d.category ?? "other"} onChange={(e) => recategorise(d.document_version_id, e.target.value)}
                    aria-label={`Kind of ${d.filename}`} title={d.category_source === "user" ? "Set by a person" : "Sorted automatically; change it if wrong"}>
                    {Object.entries(CATEGORY_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                ) : <span className="badge badge-quiet">{CATEGORY_LABEL[d.category ?? "other"]}</span>}
              </li>
            ))}
          </ul>
        )}
    </section>
  );
}

export function Products({ me }: { me: Me }) {
  const [products, setProducts] = useState<Product[]>([]);
  const [docs, setDocs] = useState<LibraryDocument[]>([]);
  const [name, setName] = useState("");
  const [model, setModel] = useState("");
  const [oem, setOem] = useState("");
  const [error, setError] = useState<string | null>(null);
  const canEdit = me.permissions.includes("company.manage");
  const load = useCallback(() => Promise.all([api.products(), api.libraryDocuments()]).then(([p, d]) => { setProducts(p); setDocs(d); })
    .catch((e) => setError(e instanceof ApiError ? e.problem.title : String(e))), []);
  useEffect(() => { load(); }, [load]);

  async function addProduct(e: FormEvent) {
    e.preventDefault();
    try {
      await api.createProduct({ name: name.trim(), model: model.trim() || null, oem: oem.trim() || null });
      setName(""); setModel(""); setOem("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.problem.title : String(err));
    }
  }
  async function upload(pid: string, files: FileList | null) {
    if (!files?.length) return;
    try {
      for (const f of Array.from(files)) await api.uploadLibrary(f, "product_document", pid);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.problem.title : String(err));
    }
  }
  return (
    <section className="library">
      <h2>Products we offer</h2>
      <p className="quiet-text small">Datasheets and brochures per product. Product compliance on a tender reads these.</p>
      {error && <p className="error">{error}</p>}
      {canEdit && (
        <form className="add-record" onSubmit={addProduct} aria-label="Add a product">
          <label className="field grow"><span>Product</span><input value={name} onChange={(e) => setName(e.target.value)} required aria-label="Product name" /></label>
          <label className="field"><span>Model</span><input value={model} onChange={(e) => setModel(e.target.value)} aria-label="Model" /></label>
          <label className="field"><span>OEM</span><input value={oem} onChange={(e) => setOem(e.target.value)} aria-label="OEM" /></label>
          <button type="submit" className="primary">Add product</button>
        </form>
      )}
      {products.length === 0 ? <p className="empty">No products yet.</p> : (
        <ul className="card-grid">{products.map((p) => (
          <li key={p.product_id} className="item-card col">
            <strong>{p.name}{p.model ? ` ${p.model}` : ""}</strong>
            <span className="quiet-text small">{p.oem ?? "OEM not set"} · {p.documents} document(s)</span>
            <ul className="mini-files">{docs.filter((d) => d.product_id === p.product_id).map((d) => <li key={d.document_version_id}>{d.filename}</li>)}</ul>
            {canEdit && <label className="file-btn small-btn">Add datasheet<input type="file" accept=".pdf,.docx,.xlsx" multiple onChange={(e) => { upload(p.product_id, e.target.files); e.target.value = ""; }} aria-label={`Upload documents for ${p.name}`} /></label>}
          </li>
        ))}</ul>
      )}
    </section>
  );
}
