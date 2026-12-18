import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { ExtractedRequirement } from "../contracts/generated";
import { foundBy, RequirementList } from "./RequirementList";

afterEach(cleanup);

const base = { tender_id: "t", category: "eligibility", modality: "mandatory", confidence: 0.9, review_status: "pending", run_id: "r",
  subcategory: "Annexure 02 - Evaluation Terms", sources: [] } as unknown as ExtractedRequirement;
const items = [
  { ...base, requirement_id: "1", text: "Turnover of Rs. 12 Crore", found_by: ["rules", "model"], order_key: "0077.1" },
  { ...base, requirement_id: "2", text: "Bidder must not be blacklisted", found_by: ["model"], order_key: "0076.1" },
  { ...base, requirement_id: "3", text: "Bidder should have offices in Mumbai", found_by: ["rules"], order_key: "0079.1" },
] as ExtractedRequirement[];

describe("RequirementList", () => {
  it("says who found each item and filters by it", () => {
    expect(items.map(foundBy)).toEqual(["rules+model", "model", "rules"]);
    expect(foundBy({ ...base, attribute: "gem.emd_amount" } as ExtractedRequirement)).toBe("gem_fields");
    render(<RequirementList items={items} statusOf={(r) => r.review_status} docName={() => ""} selectedId={null}
      onSelect={() => {}} renderSelected={() => null} />);
    expect(screen.getByText("Model only")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Found by model only/ }));
    expect(screen.queryByText("Turnover of Rs. 12 Crore")).toBeNull();
    expect(screen.getByText("Bidder must not be blacklisted")).toBeTruthy();
  });
});
