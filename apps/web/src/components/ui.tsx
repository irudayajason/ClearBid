// Small building blocks shared by the pages (D-018): a switch instead of a checkbox, a segmented control instead of a
// select with three options, chips to filter a list, a search box, a side drawer and a type-to-confirm dialog.
import { Fragment, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

/** Drawers and dialogs render at the end of <body>, above the top bar and outside any animated (transformed) page. */
const toBody = (n: ReactNode) => (typeof document === "undefined" ? n : createPortal(n, document.body));

/** An on/off switch. Keyboard: space or enter. */
export function Switch({ checked, onChange, label, hint, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string;
  hint?: string; disabled?: boolean }) {
  const id = useId();
  return (
    <div className={`switch-row${disabled ? " is-disabled" : ""}`}>
      <span className="switch-text"><label htmlFor={id}>{label}</label>{hint && <span className="quiet-text small">{hint}</span>}</span>
      <button id={id} type="button" role="switch" aria-checked={checked} aria-label={label} disabled={disabled}
        className={`switch${checked ? " on" : ""}`} onClick={() => onChange(!checked)}><span className="knob" /></button>
    </div>
  );
}

/** A row of pills where exactly one is chosen. */
export function Segmented<T extends string>({ value, options, onChange, label, size = "md" }: { value: T; label: string; size?: "sm" | "md";
  options: { value: T; label: ReactNode; count?: number | null }[]; onChange: (v: T) => void }) {
  return (
    <div className={`segmented seg-${size}`} role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={value === o.value} className={value === o.value ? "on" : ""}
          onClick={() => onChange(o.value)}>
          {o.label}{o.count != null && <span className="seg-count num">{o.count.toLocaleString("en-IN")}</span>}
        </button>
      ))}
    </div>
  );
}

/** Filter chips: several may be on, or one when `single`. */
export function Chips<T extends string>({ items, value, onChange, label, single }: { items: { value: T; label: string; count?: number; tone?: string }[];
  value: T[]; onChange: (v: T[]) => void; label: string; single?: boolean }) {
  return (
    <div className="chip-row" role="group" aria-label={label}>
      {items.map((it) => {
        const on = value.includes(it.value);
        return (
          <button key={it.value} type="button" aria-pressed={on} className={`fchip${on ? " on" : ""}${it.tone ? ` ${it.tone}` : ""}`}
            onClick={() => onChange(single ? (on ? [] : [it.value]) : on ? value.filter((v) => v !== it.value) : [...value, it.value])}>
            {it.label}{it.count != null && <span className="num">{it.count.toLocaleString("en-IN")}</span>}
          </button>
        );
      })}
    </div>
  );
}

export function SearchBox({ value, onChange, placeholder, label, autoFocus, onEnter, kbd }: { value: string; onChange: (v: string) => void;
  placeholder?: string; label: string; autoFocus?: boolean; onEnter?: () => void; kbd?: string }) {
  return (
    <div className="searchbox">
      <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M20 20l-3.5-3.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
      <input type="search" value={value} placeholder={placeholder} aria-label={label} autoFocus={autoFocus}
        onChange={(e) => onChange(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && onEnter) onEnter(); }} />
      {value ? <button type="button" className="sb-clear" aria-label="Clear search" onClick={() => onChange("")}>×</button>
        : kbd ? <kbd>{kbd}</kbd> : null}
    </div>
  );
}

/** Text with [[matched words]] from the hub's search, shown highlighted. */
export function Snippet({ text }: { text: string }) {
  const parts = (text ?? "").split(/(\[\[.*?\]\])/g);
  return <>{parts.map((p, i) => p.startsWith("[[") && p.endsWith("]]") ? <mark key={i}>{p.slice(2, -2)}</mark> : <Fragment key={i}>{p}</Fragment>)}</>;
}

/** A panel that slides in from the right. Escape or the backdrop closes it. */
export function Drawer({ open, onClose, title, children, wide }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", esc);
    ref.current?.focus();
    return () => document.removeEventListener("keydown", esc);
  }, [open, onClose]);
  if (!open) return null;
  return toBody(
    <div className="drawer-wrap" role="presentation">
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className={`drawer${wide ? " wide" : ""}`} role="dialog" aria-modal="true" aria-label={typeof title === "string" ? title : undefined} tabIndex={-1} ref={ref}>
        <header className="drawer-head"><h2>{title}</h2><button className="icon-btn" aria-label="Close" onClick={onClose}>×</button></header>
        <div className="drawer-body">{children}</div>
      </aside>
    </div>,
  );
}

/** Asks the person to type a word (the tender's title) before something that cannot be undone. */
export function ConfirmDialog({ open, title, body, word, action, onCancel, onConfirm }: { open: boolean; title: string; body: ReactNode; word: string;
  action: string; onCancel: () => void; onConfirm: () => Promise<void> }) {
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (open) { setTyped(""); setError(null); } }, [open]);
  if (!open) return null;
  const norm = (s: string) => s.trim().replace(/\s+/g, " ").toLowerCase();
  const ok = norm(typed) === norm(word);
  return toBody(
    <div className="modal-wrap" role="presentation">
      <div className="drawer-backdrop" onClick={onCancel} />
      <div className="modal pop" role="alertdialog" aria-modal="true" aria-label={title}>
        <h2>{title}</h2>
        <div className="modal-body">{body}</div>
        <label className="field"><span>Type <strong>{word}</strong> to confirm</span>
          <input value={typed} onChange={(e) => setTyped(e.target.value)} autoFocus aria-label="Confirmation" /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <div className="modal-foot">
          <button type="button" className="quiet" onClick={onCancel}>Keep it</button>
          <button type="button" className="danger" disabled={!ok || busy} onClick={async () => {
            setBusy(true); setError(null);
            try { await onConfirm(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
          }}>{busy ? "Working…" : action}</button>
        </div>
      </div>
    </div>,
  );
}

/** A coloured state dot with a word, for ok / warn / stop / wait. */
export function StateDot({ state, children }: { state: string; children?: ReactNode }) {
  return <span className={`sdot sdot-${state}`}><span className="dot" aria-hidden="true" />{children}</span>;
}
