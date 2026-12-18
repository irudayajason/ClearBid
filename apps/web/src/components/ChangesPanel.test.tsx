import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Amendment, DocumentMetadata, ExtractedRequirement } from "../contracts/generated";
import { ChangesPanel } from "./ChangesPanel";

afterEach(cleanup);

const src = { document_version_id: "c1", page: 2, quote: "Rs. 10 Crore", verification: "verbatim" } as Amendment["sources"][0];
const base = { tender_id: "t", document_version_id: "c1", run_id: "r", confidence: 0.9, sources: [src], status: "open", note: null, row_version: 1,
  normalized: null, serial: null } as unknown as Amendment;
const amendments: Amendment[] = [
  { ...base, amendment_id: "a1", kind: "clause_change", serial: "1", refers_to: { page: 77, clause: "4.2" }, existing_text: "Rs. 12 Crore",
    amended_text: "Rs. 10 Crore", affected: [{ requirement_id: "q1", basis: "text", score: 0.9 }, { requirement_id: "q2", basis: "page", score: 0.3 }] },
  { ...base, amendment_id: "a2", kind: "date_change", refers_to: { page: null, clause: null }, existing_text: null,
    amended_text: "extended to 15.03.2026", affected: [],
    normalized: { operator: "eq", value: "2026-03-15T15:00:00", unit: "IST", field: "submission_at" } },
];
const reqs = [
  { requirement_id: "q1", text: "Average annual turnover of Rs. 12 Crore", sources: [] },
  { requirement_id: "q2", text: "Something else on page 77", sources: [] },
] as unknown as ExtractedRequirement[];

describe("ChangesPanel", () => {
  it("shows was and now, the linked items, and marks an amendment read or applies its date", async () => {
    const onAck = vi.fn().mockResolvedValue(undefined);
    const onItem = vi.fn();
    const load = vi.fn().mockResolvedValue({ old_version_id: "v1", new_version_id: "v2", unchanged: 4, changed: [], added: [], removed: [],
      counts: { changed: 0, added: 0, removed: 0 } });
    const docs = [{ document_version_id: "v2", filename: "RFP.pdf", version_no: 2 }] as DocumentMetadata[];
    render(<ChangesPanel amendments={amendments} reqs={reqs} docs={docs} docName={() => "Corrigendum.pdf"} canAck onShow={vi.fn()}
      onItem={onItem} onAck={onAck} loadChanges={load} />);
    expect(screen.getByText("2 of 2 not yet read")).toBeTruthy();
    expect(screen.getByText("“Rs. 12 Crore”")).toBeTruthy();
    expect(screen.getByText("1 other requirement(s) sit on the referenced page.")).toBeTruthy();   // page-only links are not listed as touched
    fireEvent.click(screen.getByText("Average annual turnover of Rs. 12 Crore"));
    expect(onItem).toHaveBeenCalledWith(reqs[0]);
    fireEvent.click(screen.getByText("Mark read and use this date"));
    expect(onAck).toHaveBeenCalledWith("a2", { note: null, row_version: 1, status: "acknowledged", apply_date: true });
    await waitFor(() => expect(screen.getByTestId("version-diff").textContent).toMatch(/4 unchanged/));
  });
});
