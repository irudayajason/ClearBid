import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ConflictRecord, ExtractedRequirement } from "../contracts/generated";
import { CategoryBars } from "./CategoryBars";
import { ConflictsPanel } from "./ConflictsPanel";
import { factValue, gemFacts, inr } from "./facts";

afterEach(cleanup);

const gem = (attr: string, value: unknown, extra: Partial<ExtractedRequirement> = {}) =>
  ({ requirement_id: attr, attribute: `gem.${attr}`, modality: "informational", normalized: { operator: "eq", value }, sources: [], ...extra }) as unknown as ExtractedRequirement;

const src = (vid: string, page: number, quote: string) =>
  ({ document_version_id: vid, page, bbox: [1, 1, 2, 2], block_id: null, table_id: null, row: null, quote, verification: "verbatim", source_url: null });
const conflict = { conflict_id: "c1", tender_id: "t", attribute: "gem.mse_relaxation", severity: "critical", status: "open", resolution: null,
  values: [{ value: "No (GeM bid)", source: src("gem", 1, "MSE Relaxation: No") },
           { value: "Yes: MSE / Start-ups - Rs. 7.50 Crores", source: src("rfp", 77, "turnover of Rs. 12 Crore (MSE / Start-ups - Rs. 7.50 Crores)") }] } as unknown as ConflictRecord;

describe("Tender overview pieces", () => {
  it("shows GeM facts the Indian way, in a fixed order, and says when one is not stated", () => {
    expect([inr(1e7), inr(7.5e7), inr(5e6), inr(5000)]).toEqual(["₹1 crore", "₹7.5 crore", "₹50 lakh", "₹5,000"]);
    expect(factValue("min_avg_turnover", gem("min_avg_turnover", 1200))).toBe("₹12 crore");
    expect(factValue("estimated_value", gem("estimated_value", null, { modality: "not_stated", normalized: null }))).toBe("Not stated");
    const facts = gemFacts([gem("emd_amount", 10000000), gem("bid_number", "GEM/2026/B/7721392"), { attribute: "obligation.emd" } as ExtractedRequirement]);
    expect(facts.map((f) => [f.label, f.value])).toEqual([["GeM bid number", "GEM/2026/B/7721392"], ["EMD (bid security)", "₹1 crore"]]);
  });

  it("orders categories largest first and opens one on click", () => {
    const pick = vi.fn();
    render(<CategoryBars counts={{ legal: 3, technical: 9, emd: 0 }} labels={{ legal: "Legal", technical: "Technical" }} onPick={pick} />);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["Technical9", "Legal3"]);
    fireEvent.click(screen.getByText("Legal"));
    expect(pick).toHaveBeenCalledWith("legal");
  });

  it("shows both sides of a conflict and asks for a note before resolving", async () => {
    const resolve = vi.fn().mockResolvedValue(undefined);
    const show = vi.fn();
    render(<ConflictsPanel conflicts={[conflict]} checks={[{ attribute: "min_avg_turnover", label: "Minimum average annual turnover", gem: "₹12 crore", found: 1, agree: 1, differ: 0 }]}
      checkedAt={new Date().toISOString()} docName={(v) => (v === "rfp" ? "RFP.pdf" : "GeM.pdf")} canResolve canRun={false} running={false}
      onShow={show} onResolve={resolve} onRun={() => {}} />);
    expect(screen.getByText("MSE relaxation in turnover or experience")).toBeTruthy();
    expect(screen.getByText("Yes: MSE / Start-ups - Rs. 7.50 Crores")).toBeTruthy();
    expect(screen.getByText("All agree")).toBeTruthy();
    fireEvent.click(screen.getAllByText("Show in document")[1]);
    expect(show.mock.calls[0][0].page).toBe(77);
    const save = screen.getByText("Save") as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Resolution note"), { target: { value: "Ask which turnover applies to MSEs" } });
    fireEvent.click(save);
    expect(resolve).toHaveBeenCalledWith("c1", "raised_prebid", "Ask which turnover applies to MSEs");
  });
});
