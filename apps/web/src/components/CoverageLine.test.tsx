import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { CoverageLine } from "./CoverageLine";

afterEach(cleanup);
const base = { document_version_id: "v", pages_total: 7, pages_ok: 7, failed_pages: [], no_text_pages: [], fallback_pages: [] };

describe("CoverageLine", () => {
  it("says a scanned document was not read at all", () => {
    render(<CoverageLine coverage={{ ...base, pages_ok: 0, failed_pages: [1, 2, 3, 4, 5, 6, 7], no_text_pages: [1, 2, 3, 4, 5, 6, 7] }} />);
    expect(screen.getByText(/No text layer on any page/).textContent).toMatch(/nothing was read/);
  });

  it("lists partial no-text pages, failures and fallback pages", () => {
    render(<CoverageLine coverage={{ ...base, pages_total: 214, failed_pages: [9, 70], no_text_pages: [70], fallback_pages: [4, 5] }} />);
    expect(screen.getByText(/1 of 214 pages have no text layer and were not read \(OCR is switched off\): 70/)).toBeTruthy();
    expect(screen.getByText(/1 pages failed to parse: 9/)).toBeTruthy();
    expect(screen.getByText(/2 pages recovered by the fallback reader: 4, 5/)).toBeTruthy();
  });

  it("says which pages were read by OCR (D-009)", () => {
    render(<CoverageLine coverage={{ ...base, ocr_pages: [1, 2, 3, 4, 5, 6, 7] }} />);
    expect(screen.getByText(/All 7 pages read by OCR/).textContent).toMatch(/Hindi text is not read/);
    cleanup();
    render(<CoverageLine coverage={{ ...base, ocr_pages: [3, 4] }} />);
    expect(screen.getByText(/2 of 7 pages read by OCR, so check their quotes against the page: 3, 4/)).toBeTruthy();
    expect(screen.queryByText("All 7 pages read")).toBeNull();
  });

  it("confirms a fully read document and an unparsed one", () => {
    render(<CoverageLine coverage={base} />);
    expect(screen.getByText("All 7 pages read")).toBeTruthy();
    cleanup();
    render(<CoverageLine coverage={null} />);
    expect(screen.getByText("Not parsed yet")).toBeTruthy();
  });
  it("names the parser that read the document", () => {
    render(<CoverageLine coverage={{ ...base, parser: { name: "docling", version: "2.145.0" } }} />);
    expect(screen.getByText(/Read by Docling 2\.145\.0/)).toBeTruthy();
  });
});
