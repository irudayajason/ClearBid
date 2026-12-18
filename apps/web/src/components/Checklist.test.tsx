import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ChecklistItem, ExtractedRequirement } from "../contracts/generated";
import { ChecklistPanel, checklistProgress } from "./ChecklistPanel";
import { isSecondary, RequirementList } from "./RequirementList";

afterEach(cleanup);

const src = { document_version_id: "v1", page: 72, quote: "Integrity pact", verification: "verbatim" } as ChecklistItem["sources"][0];
const base = { tender_id: "t", run_id: "r", sources: [src], status: "pending", row_version: 1 } as unknown as ChecklistItem;
const items: ChecklistItem[] = [
  { ...base, checklist_item_id: "1", group: "bid_documents", name: "Integrity pact", serial: "16", form_ref: "Annexure 20", status: "done" },
  { ...base, checklist_item_id: "2", group: "bid_documents", name: "Covering letter", serial: "1", form_ref: "Bidder to provide" },
  { ...base, checklist_item_id: "3", group: "eligibility_proof", name: "Covering letter", serial: "A1", for_requirement: "Bidder must be a company" },
  { ...base, checklist_item_id: "4", group: "money", name: "Earnest money deposit (EMD)", form_ref: "EMD amount: 10000000", status: "not_applicable" },
];

describe("ChecklistPanel", () => {
  it("shows progress by group, flags a name listed twice and ticks an item off in one click", async () => {
    expect(checklistProgress(items)).toEqual({ done: 1, total: 3 });            // "not applicable" is not counted
    const onUpdate = vi.fn().mockResolvedValue(undefined);
    const onShow = vi.fn();
    render(<ChecklistPanel items={items} docName={() => "RFP.pdf"} canEdit onShow={onShow} onUpdate={onUpdate} />);
    expect(screen.getByText("Documents the bid must contain")).toBeTruthy();
    expect(screen.getByText("Form: Annexure 20")).toBeTruthy();
    expect(screen.getAllByText("Listed twice")).toHaveLength(2);
    expect(screen.getByText("For: Bidder must be a company")).toBeTruthy();
    fireEvent.click(screen.getAllByLabelText("Done: Covering letter")[0]);       // the bid document, listed first
    expect(onUpdate).toHaveBeenCalledWith("2", { status: "done", row_version: 1 });
    fireEvent.click(screen.getAllByText("Show in document")[0]);
    expect(onShow).toHaveBeenCalledWith(src);
    fireEvent.click(within(screen.getByRole("radiogroup", { name: "Show" })).getByRole("radio", { name: "Done" }));
    expect(screen.queryByText("Form: Bidder to provide")).toBeNull();
  });

  it("is read-only without the checklist permission", () => {
    render(<ChecklistPanel items={items} docName={() => ""} canEdit={false} onShow={() => {}} onUpdate={vi.fn()} />);
    expect(screen.queryByPlaceholderText("Owner")).toBeNull();
    expect((screen.getAllByRole("checkbox")[0] as HTMLInputElement).disabled).toBe(true);
  });
});

describe("RequirementList (D-007)", () => {
  const req = { tender_id: "t", category: "legal", confidence: 0.9, review_status: "pending", run_id: "r", sources: [] } as unknown as ExtractedRequirement;
  const reqs = [
    { ...req, requirement_id: "a", text: "The bidder shall deliver: Approved plan.", modality: "mandatory", found_by: ["rules"] },
    { ...req, requirement_id: "b", text: "The Bank shall have the right to cancel.", modality: "informational", found_by: ["rules"] },
    { ...req, requirement_id: "c", text: "Failover Testing", modality: "unknown", found_by: ["model"] },
  ] as ExtractedRequirement[];

  it("hides buyer terms and unconfirmed model suggestions until asked", () => {
    expect(reqs.map(isSecondary)).toEqual([false, true, true]);
    render(<RequirementList items={reqs} statusOf={(r) => r.review_status} docName={() => ""} selectedId={null}
      onSelect={() => {}} renderSelected={() => null} />);
    expect(screen.queryByText("Failover Testing")).toBeNull();
    expect(screen.getByText(/buyer terms and unconfirmed model suggestions are hidden/)).toBeTruthy();
    fireEvent.click(screen.getByText("Show them"));
    expect(screen.getByText("Failover Testing")).toBeTruthy();
    expect(screen.getByText("The Bank shall have the right to cancel.")).toBeTruthy();
  });
});
