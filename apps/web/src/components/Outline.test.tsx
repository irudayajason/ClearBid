import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { isNoise, Outline } from "./Outline";

afterEach(cleanup);

const entries = [
  { title: "Annexure 02 - Evaluation Terms", level: 1, page: 76, block_id: "a" },
  { title: "A. Eligibility Criteria Compliance", level: 2, page: 76, block_id: "b" },
  { title: "OR", level: 3, page: 77, block_id: "c" },
  { title: "Annexure 04 - Bid Security", level: 1, page: 85, block_id: "d" },
];

describe("Outline", () => {
  it("hides parser noise and marks the section being read", () => {
    expect([isNoise("OR"), isNoise("(Bidder need to provide"), isNoise("Amount: Rs. ______"), isNoise("1. Scope")]).toEqual([true, true, true, false]);
    render(<Outline entries={entries} page={80} onGo={() => {}} />);
    expect(screen.queryByText("OR")).toBeNull();
    expect(screen.getByText("A. Eligibility Criteria Compliance").closest("button")?.getAttribute("aria-current")).toBe("location");
  });

  it("goes to a section's page", () => {
    const onGo = vi.fn();
    render(<Outline entries={entries} page={1} onGo={onGo} />);
    fireEvent.click(screen.getByText("Annexure 04 - Bid Security"));
    expect(onGo).toHaveBeenCalledWith(85);
  });
});
