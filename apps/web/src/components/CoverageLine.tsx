// Page coverage of one parsed document (P3-01). Every page that was not read, or was read in a weaker way, is shown.
// D-009: OCR is dormant (TIP_OCR=1 on the worker). Pages with no text layer are not read and are listed as such. If
// OCR is switched on, OCR pages are named, because recognised text can be wrong and Hindi is not read.
// 7 Dec 2026: names the parser that read the document (Docling and its version), and when, from the coverage response.
import type { Coverage } from "../api/client";

const PARSER: Record<string, string> = { docling: "Docling", pdfplumber: "pdfplumber" };

function pageList(pages: number[]) {
  return pages.length > 12 ? `${pages.slice(0, 12).join(", ")} and ${pages.length - 12} more` : pages.join(", ");
}

export function CoverageLine({ coverage }: { coverage: Coverage | null | undefined }) {
  if (coverage === undefined) return null;
  if (coverage === null) return <span className="quiet-text">Not parsed yet</span>;
  const { pages_total: total, no_text_pages: noText, fallback_pages: fallback } = coverage;
  const ocr = coverage.ocr_pages ?? [];
  const otherFailed = coverage.failed_pages.filter((p) => !noText.includes(p));
  const lines = [];
  if (noText.length === total) {
    lines.push(<span key="all" className="cov cov-bad">No text layer on any page (a scan or a printed-to-PDF file), so nothing was read. OCR is switched off.</span>);
  } else {
    if (ocr.length === total)
      lines.push(<span key="ocr" className="cov cov-warn">All {total} pages read by OCR from the page image. Check quotes against the page; Hindi text is not read.</span>);
    else if (ocr.length > 0)
      lines.push(<span key="ocr" className="cov cov-warn">{ocr.length} of {total} pages read by OCR, so check their quotes against the page: {pageList(ocr)}</span>);
    if (noText.length > 0)
      lines.push(<span key="nt" className="cov cov-warn">{noText.length} of {total} pages have no text layer and were not read (OCR is switched off): {pageList(noText)}</span>);
    if (otherFailed.length > 0)
      lines.push(<span key="f" className="cov cov-bad">{otherFailed.length} pages failed to parse: {pageList(otherFailed)}</span>);
    if (fallback.length > 0)
      lines.push(<span key="fb" className="cov cov-note">{fallback.length} pages recovered by the fallback reader: {pageList(fallback)}</span>);
    if (lines.length === 0) lines.push(<span key="ok" className="cov cov-ok">All {total} pages read</span>);
  }
  const by = coverage.parser;
  const when = coverage.parsed_at ? new Date(coverage.parsed_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : null;
  return (
    <div className="coverage" data-testid="coverage">
      {lines}
      {by && <span className="cov-by" title="The document reader that turned the PDF into text, tables and headings">
        Read by {PARSER[by.name] ?? by.name} {by.version}{fallback.length > 0 ? " (pdfplumber for recovered pages)" : ""}{when ? ` on ${when}` : ""}</span>}
    </div>
  );
}
