// Document outline: the tender's own headings, nested by their numbering, each with its page (D-004).
import type { OutlineEntry } from "../api/client";

type Props = { entries: OutlineEntry[]; page: number; onGo: (page: number) => void };

// Lines the parser took for headings but no reader would: "OR", "(Bidder need to ...", "Amount: Rs. ____".
export function isNoise(title: string) {
  const t = title.trim();
  return (t.match(/[A-Za-z]/g) ?? []).length < 3 || t.startsWith("(") || /_{3,}/.test(t);
}

export function Outline({ entries: all, page, onGo }: Props) {
  const entries = all.filter((e) => !isNoise(e.title));
  if (entries.length === 0) return <p className="quiet-text">No headings found in this document.</p>;
  // The section you are reading: the last heading at or before the current page.
  let current = -1;
  entries.forEach((e, i) => { if (e.page <= page) current = i; });
  return (
    <ol className="outline" aria-label="Document outline">
      {entries.map((e, i) => (
        <li key={e.block_id + i} className={`lvl-${Math.min(e.level, 4)}${i === current ? " here" : ""}`}>
          <button onClick={() => onGo(e.page)} aria-current={i === current ? "location" : undefined}>
            <span className="o-title">{e.title}</span>
            <span className="o-page num">{e.page}</span>
          </button>
        </li>
      ))}
    </ol>
  );
}
