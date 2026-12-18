import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { verificationLabel } from "./verification";

vi.mock("pdfjs-dist", () => ({ GlobalWorkerOptions: {}, getDocument: vi.fn(() => ({ promise: new Promise(() => {}), destroy: vi.fn() })) }));
vi.mock("pdfjs-dist/build/pdf.worker.min.mjs?url", () => ({ default: "" }));
class RO { observe() {} disconnect() {} }
(globalThis as unknown as { ResizeObserver: typeof RO }).ResizeObserver = RO;

const { DocumentViewer } = await import("./DocumentViewer");
afterEach(cleanup);

describe("DocumentViewer", () => {
  it("draws the evidence box only on its own page, scaled from PDF points", () => {
    const { rerender } = render(<DocumentViewer url="/doc.pdf" page={77} onPage={() => {}} highlight={{ page: 77, bbox: [72, 410, 300, 470] }} />);
    const box = screen.getByTestId("highlight");
    const scale = 700 / 595;                                   // default frame width over A4 width
    expect(parseFloat(box.style.left)).toBeCloseTo(72 * scale);
    expect(parseFloat(box.style.width)).toBeCloseTo(228 * scale);
    rerender(<DocumentViewer url="/doc.pdf" page={78} onPage={() => {}} highlight={{ page: 77, bbox: [72, 410, 300, 470] }} />);
    expect(screen.queryByTestId("highlight")).toBeNull();
  });

  it("moves between pages and explains an empty viewer", () => {
    const onPage = vi.fn();
    render(<DocumentViewer url="/doc.pdf" page={2} onPage={onPage} />);
    fireEvent.click(screen.getByLabelText("Next page"));
    fireEvent.click(screen.getByLabelText("Previous page"));
    expect(onPage.mock.calls).toEqual([[3], [1]]);
    cleanup();
    render(<DocumentViewer url={null} page={1} onPage={onPage} />);
    expect(screen.getByText(/Choose a document on the left/)).toBeTruthy();
  });

  it("warns loudly about unverified quotes", () => {
    expect(verificationLabel("unverified")).toMatch(/NOT found/);
    expect(verificationLabel("verbatim")).toMatch(/exactly/);
  });
});
