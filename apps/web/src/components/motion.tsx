// Motion helpers (UI redesign, 4 Dec 2026). Everything here respects prefers-reduced-motion: numbers jump straight to
// their value and nothing slides. No animation library; CSS does the moving, these hooks only measure and count.
import { CSSProperties, ReactNode, useEffect, useRef, useState } from "react";

export function reducedMotion() {
  return typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

/** Counts from the last shown value to `value` with an ease-out, so a changing number visibly moves. */
export function useCountUp(value: number, ms = 900) {
  const [shown, setShown] = useState(reducedMotion() ? value : 0);
  const from = useRef(shown);
  useEffect(() => {
    if (reducedMotion() || typeof requestAnimationFrame === "undefined") { setShown(value); return; }
    const start = performance.now(), a = from.current;
    let raf = 0;
    const tick = (t: number) => {
      const k = Math.min(1, (t - start) / ms);
      const v = a + (value - a) * (1 - Math.pow(1 - k, 3));
      setShown(v);
      from.current = v;
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value, ms]);
  return Math.round(shown);
}

export function CountUp({ value, className = "num" }: { value: number; className?: string }) {
  const n = useCountUp(value);
  // The final value is what assistive technology reads; the moving one is decoration.
  return <span className={className} aria-label={value.toLocaleString("en-IN")}><span aria-hidden="true">{n.toLocaleString("en-IN")}</span></span>;
}

/** Children rise into place one after another. */
export function Stagger({ children, className = "", as: Tag = "div", step = 45, ...rest }:
  { children: ReactNode[]; className?: string; as?: "div" | "ul" | "ol" | "section"; step?: number } & Record<string, unknown>) {
  return (
    <Tag className={`stagger ${className}`} {...rest}>
      {children.filter(Boolean).map((c, i) => (
        <StaggerItem key={i} i={i} step={step} tag={Tag === "ul" || Tag === "ol" ? "li" : "div"}>{c}</StaggerItem>
      ))}
    </Tag>
  );
}

function StaggerItem({ children, i, step, tag: Tag }: { children: ReactNode; i: number; step: number; tag: "li" | "div" }) {
  return <Tag className="rise" style={{ "--d": `${i * step}ms` } as CSSProperties}>{children}</Tag>;
}

/** A small "time left" chip: orange when a week or less remains. */
export function Countdown({ at, label = "Closes" }: { at?: string | null; label?: string }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 60_000); return () => clearInterval(t); }, []);
  if (!at) return <span className="chip chip-quiet">Closing date not stated</span>;
  const ms = new Date(at).getTime() - now;
  if (ms < 0) return <span className="chip chip-quiet">Closed</span>;
  const d = Math.floor(ms / 86_400_000), h = Math.floor((ms % 86_400_000) / 3_600_000);
  const text = d > 0 ? `${d} day${d === 1 ? "" : "s"}${d < 7 ? ` ${h} h` : ""}` : `${h} h ${Math.floor((ms % 3_600_000) / 60_000)} min`;
  return <span className={`chip ${d < 7 ? "chip-hot" : "chip-calm"}`}><span className="chip-dot" />{label} in <span className="num">{text}</span></span>;
}
