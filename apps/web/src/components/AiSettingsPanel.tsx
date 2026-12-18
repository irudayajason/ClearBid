// D-016: where the model runs. The API key is typed here once and stored encrypted on the hub; it is never shown again,
// only "a key is saved, ending …abcd". AI is used in three places only, each with its own switch (D-018: tiles and switches).
import { FormEvent, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { AiProviderId, AiSettings, AiTest } from "../api/client";
import { fmtDate } from "../pages/Tenders";
import { Switch } from "./ui";

const WHERE: Record<string, string> = { ollama: "On this computer", sarvam: "India", groq: "Cloud", gemini: "Google cloud", openai_compatible: "Any OpenAI-style API" };

export function AiSettingsPanel() {
  const [cur, setCur] = useState<AiSettings | null>(null);
  const [provider, setProvider] = useState<AiProviderId>("ollama");
  const [model, setModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [key, setKey] = useState("");
  const [uses, setUses] = useState({ use_for_extraction: true, use_for_summaries: true, use_for_compliance: false });
  const [parallel, setParallel] = useState(4);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [test, setTest] = useState<AiTest | null>(null);
  const [testing, setTesting] = useState(false);

  function fill(s: AiSettings) {
    setCur(s); setProvider(s.provider); setModel(s.model); setBaseUrl(s.base_url); setParallel(s.parallel);
    setUses({ use_for_extraction: s.use_for_extraction, use_for_summaries: s.use_for_summaries, use_for_compliance: s.use_for_compliance });
  }
  useEffect(() => { api.aiSettings().then(fill).catch((e) => setError(e instanceof ApiError ? e.problem.title : String(e))); }, []);
  if (!cur) return <section className="checks"><h2>AI provider</h2><p className="quiet-text">{error ?? "Loading…"}</p></section>;

  const info = cur.providers[provider];
  const keepsKey = cur.key_set && provider !== "ollama";
  function pick(p: AiProviderId) {
    setProvider(p);
    setModel(cur!.providers[p].model || (p === cur!.provider ? cur!.model : ""));
    setBaseUrl(cur!.providers[p].base_url);
    setTest(null);
  }
  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null); setSaved(false); setTest(null);
    try {
      fill(await api.saveAiSettings({ provider, model: model.trim(), base_url: baseUrl.trim() || null, api_key: key.trim() || null, ...uses, parallel }));
      setKey("");
      setSaved(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.problem.title : String(err));
    }
  }
  async function runTest() {
    setTesting(true); setTest(null);
    try { setTest(await api.testAi()); } catch (err) { setError(err instanceof ApiError ? err.problem.title : String(err)); }
    setTesting(false);
  }

  return (
    <section className="card-section ai-panel" aria-label="AI settings">
      <h2>AI provider</h2>
      <p className="quiet-text small">Reading, rules, GeM fields, dates, the checklist and conflicts never use AI. AI is used only where switched on below,
        and every AI answer is checked against the page before anyone sees it.</p>
      <form className="ai-form" onSubmit={save}>
        <div className="provider-tiles" role="radiogroup" aria-label="AI provider">
          {(Object.keys(cur.providers) as AiProviderId[]).map((p) => (
            <button key={p} type="button" role="radio" aria-checked={provider === p} className={`provider-tile${provider === p ? " on" : ""}`} onClick={() => pick(p)}>
              <strong>{cur.providers[p].label}</strong><span className="quiet-text small">{WHERE[p] ?? ""}</span>
              {cur.provider === p && <span className="badge badge-ok">In use</span>}
            </button>
          ))}
        </div>
        <p className="quiet-text small ai-note">{info.note}</p>
        <label className="field"><span>Model</span><input value={model} onChange={(e) => setModel(e.target.value)} required aria-label="Model" /></label>
        <label className="field"><span>Address{provider === "ollama" ? " (empty: the worker's own Ollama)" : ""}</span>
          <input value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder={info.base_url || "https://…/v1"} aria-label="API address" /></label>
        {provider !== "ollama" && (
          <label className="field"><span>API key {keepsKey && cur.provider === provider ? `(a key is saved, ending ${cur.key_hint}; leave empty to keep it)` : ""}</span>
            <input type="password" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" spellCheck={false}
              placeholder={keepsKey && cur.provider === provider ? "•••••••• saved" : "Paste the key"} aria-label="API key"
              required={!(keepsKey && cur.provider === provider)} /></label>
        )}
        <div className="ai-uses" role="group" aria-label="Use AI for">
          <span className="eyebrow">Use AI for</span>
          <Switch label="Checking requirements" hint="Reads every page again and finds what the rules missed. Also allows questions in Ask AI."
            checked={uses.use_for_extraction} onChange={(v) => setUses({ ...uses, use_for_extraction: v })} />
          <Switch label="Document summaries" hint="A short summary of each document on upload, labelled AI, never used for decisions."
            checked={uses.use_for_summaries} onChange={(v) => setUses({ ...uses, use_for_summaries: v })} />
          <Switch label="Compliance mapping" hint={`Against our company and product documents${provider !== "ollama" ? "; sends passages of our own documents to the provider" : ""}.`}
            checked={uses.use_for_compliance} onChange={(v) => setUses({ ...uses, use_for_compliance: v })} />
        </div>
        {provider !== "ollama" && (
          <label className="field narrow"><span>Requests at once</span>
            <input type="number" min={1} max={16} value={parallel} onChange={(e) => setParallel(Number(e.target.value) || 1)} aria-label="Parallel requests" /></label>
        )}
        <div className="ai-actions">
          <button type="submit" className="primary">Save</button>
          <button type="button" onClick={runTest} disabled={testing}>{testing ? "Testing…" : "Test the saved settings"}</button>
        </div>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {saved && !error && <p className="ok small">Saved. New jobs use it within 30 seconds.</p>}
      {test && <p className={test.ok ? "ok small" : "error small"} role="status">{test.ok ? "Working" : "Not working"}: {test.detail}
        <span className="quiet-text"> ({cur.providers[test.provider as AiProviderId]?.label ?? test.provider}, {test.model}, {test.latency_ms} ms)</span></p>}
      {cur.updated_at && <p className="quiet-text small">Last changed {fmtDate(cur.updated_at)}{cur.updated_by_name ? ` by ${cur.updated_by_name}` : ""}.</p>}
    </section>
  );
}
