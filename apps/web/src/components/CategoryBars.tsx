// Requirements by category: one series, one neutral hue (colour already means review, mandatory and corrected in
// this app), sorted largest first, value written at the end of each bar. Every row is a button that opens the list
// filtered to that category, and the label, number and share are text, so the chart is also its own table.
type Props = { counts: Record<string, number>; labels: Record<string, string>; onPick?: (category: string) => void };

export function CategoryBars({ counts, labels, onPick }: Props) {
  const rows = Object.entries(counts).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
  const total = rows.reduce((s, [, n]) => s + n, 0);
  const max = rows[0]?.[1] ?? 0;
  if (!rows.length) return <p className="quiet-text">No requirements yet.</p>;
  return (
    <ul className="cat-bars" aria-label="Requirements by category">
      {rows.map(([cat, n]) => {
        const share = Math.round((n / total) * 100);
        return (
          <li key={cat}>
            <button className="cat-row" onClick={() => onPick?.(cat)}
              title={`${labels[cat] ?? cat}: ${n.toLocaleString("en-IN")} requirements, ${share}% of all. Click to list them.`}>
              <span className="cat-label">{labels[cat] ?? cat}</span>
              <span className="cat-track"><span className="cat-fill" style={{ width: `${Math.max(2, (n / max) * 100)}%` }} /></span>
              <span className="cat-n num">{n.toLocaleString("en-IN")}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
