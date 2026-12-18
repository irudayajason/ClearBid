// Bubble navigation (UI redesign, 4 Dec 2026): a row of pills with one soft bubble that slides, with a little
// overshoot, to whichever item is active. Used for the main menu, the tender views and two-way switches.
// In "nav" mode the keys are paths and the items are links.
// Extra items can sit in a "More" bubble that opens a small menu; an item there that is active shows in the row.
import { CSSProperties, KeyboardEvent, ReactNode, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

export type BubbleItem = { key: string; label: ReactNode; badge?: number | string | null; hot?: boolean; title?: string };

type Props = {
  items: BubbleItem[]; active: string; onSelect: (key: string) => void; label: string;
  more?: BubbleItem[]; moreLabel?: string; actions?: { key: string; label: string; onClick: () => void; title?: string; danger?: boolean }[];
  mode?: "tabs" | "nav"; size?: "md" | "lg"; tone?: "dark" | "light"; className?: string;
};

export function BubbleNav({ items, active, onSelect, label, more = [], moreLabel = "More", actions = [], mode = "tabs", size = "md", tone = "light", className = "" }: Props) {
  const row = useRef<HTMLDivElement>(null);
  const [bubble, setBubble] = useState<{ x: number; w: number } | null>(null);
  const [open, setOpen] = useState(false);
  const promoted = more.find((m) => m.key === active);
  const shown = promoted ? [...items, promoted] : items;
  const rest = more.filter((m) => m.key !== active);

  const measure = useCallback(() => {
    const el = row.current?.querySelector<HTMLElement>(`[data-key="${CSS.escape(active)}"]`);
    if (el && row.current) setBubble({ x: el.offsetLeft, w: el.offsetWidth });
    else setBubble(null);
  }, [active]);
  useLayoutEffect(measure, [measure, shown.length]);
  useEffect(() => {
    if (!row.current || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(measure);
    ro.observe(row.current);
    return () => ro.disconnect();
  }, [measure]);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!row.current?.parentElement?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: globalThis.KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);

  // Arrow keys move along the row, as in any tab list.
  function onKey(e: KeyboardEvent) {
    if (mode !== "tabs" || !["ArrowLeft", "ArrowRight"].includes(e.key)) return;
    const keys = shown.map((i) => i.key);
    const next = keys[(keys.indexOf(active) + (e.key === "ArrowRight" ? 1 : keys.length - 1)) % keys.length];
    onSelect(next);
    requestAnimationFrame(() => row.current?.querySelector<HTMLElement>(`[data-key="${CSS.escape(next)}"]`)?.focus());
  }

  const hasMenu = rest.length > 0 || actions.length > 0;
  // With a menu, the row and the "More" button sit in one pill (the menu cannot live inside the scrolling row).
  return (
    <div className={`bubble-wrap bubble-${tone} bubble-${size}${hasMenu ? " has-more" : ""} ${className}`}>
      <div className="bubble-row" ref={row} role={mode === "tabs" ? "tablist" : undefined} aria-label={label} onKeyDown={onKey}>
        {bubble && <span className="bubble" aria-hidden="true" style={{ transform: `translateX(${bubble.x}px)`, width: bubble.w }} />}
        {shown.map((it) => {
          const inner = <>
            <span className="bubble-label">{it.label}</span>
            {it.badge != null && it.badge !== 0 && <span className={`bubble-badge num${it.hot ? " hot" : ""}`}>{it.badge}</span>}
          </>;
          const cls = `bubble-item${it.key === active ? " on" : ""}`;
          // In the main menu the keys are paths: real links, so a screen reader hears "link" and Cmd/Ctrl-click opens a new tab.
          if (mode === "nav") return (
            <a key={it.key} data-key={it.key} href={it.key} title={it.title} aria-current={it.key === active ? "page" : undefined} className={cls}
              onClick={(e) => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return; e.preventDefault(); setOpen(false); onSelect(it.key); }}>{inner}</a>
          );
          return (
            <button key={it.key} data-key={it.key} type="button" title={it.title} role="tab" aria-selected={it.key === active}
              tabIndex={it.key !== active ? -1 : 0} className={cls} onClick={() => { setOpen(false); onSelect(it.key); }}>{inner}</button>
          );
        })}
      </div>
      {hasMenu && (
        <div className="bubble-more">
          <button type="button" className={`bubble-item more-btn${open ? " open" : ""}`} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
            <span className="bubble-label">{moreLabel}</span>
            {rest.some((m) => m.badge) && <span className="bubble-badge num hot">{rest.reduce((n, m) => n + (typeof m.badge === "number" ? m.badge : 0), 0) || "•"}</span>}
            <span className="caret" aria-hidden="true"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="m6 9 6 6 6-6" /></svg></span>
          </button>
          {open && (
            <div className="bubble-menu" role="menu" aria-label={`${label}: ${moreLabel}`}>
              {rest.map((m, i) => (
                <button key={m.key} type="button" role="menuitem"
                  className="menu-item" style={{ "--d": `${i * 35}ms` } as CSSProperties} title={m.title}
                  onClick={() => { setOpen(false); onSelect(m.key); }}>
                  <span>{m.label}</span>
                  {m.badge != null && m.badge !== 0 && <span className={`bubble-badge num${m.hot ? " hot" : ""}`}>{m.badge}</span>}
                </button>
              ))}
              {actions.length > 0 && rest.length > 0 && <hr />}
              {actions.map((a, i) => (
                <button key={a.key} type="button" role="menuitem" className={`menu-item action${a.danger ? " danger-item" : ""}`} title={a.title}
                  style={{ "--d": `${(rest.length + i) * 35}ms` } as CSSProperties} onClick={() => { setOpen(false); a.onClick(); }}>{a.label}</button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
