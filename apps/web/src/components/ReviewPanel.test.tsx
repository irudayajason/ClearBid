import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import reqExample from "@contracts/examples/extracted-requirement.example.json";
import { ApiError, type HistoryEntry, type ReviewState } from "../api/client";
import type { ExtractedRequirement } from "../contracts/generated";
import { ReviewPanel } from "./ReviewPanel";

afterEach(cleanup);
const item = reqExample as ExtractedRequirement;      // normalized value 75000000 INR
const pending: ReviewState = { requirement_id: item.requirement_id, review_status: "pending", reviewed_value: null, reviewed_by: null,
  reviewed_by_name: null, reviewed_at: null, row_version: 3, needs_review: true };

function setup(over: Partial<Parameters<typeof ReviewPanel>[0]> = {}) {
  const submit = vi.fn().mockResolvedValue({});
  const onChanged = vi.fn();
  render(<ReviewPanel item={item} state={pending} history={[]} canReview submit={submit} onChanged={onChanged} {...over} />);
  return { submit: (over.submit as typeof submit) ?? submit, onChanged };
}

describe("ReviewPanel", () => {
  it("approves with the row version and reloads", async () => {
    const { submit, onChanged } = setup();
    fireEvent.click(screen.getByText("Approve"));
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(submit).toHaveBeenCalledWith({ target_id: item.requirement_id, action: "approve" }, 3);
  });

  it("corrects a number field: digits only, reason required, unit kept", async () => {
    const { submit } = setup();
    fireEvent.click(screen.getByText("Correct"));
    const input = screen.getByLabelText("Correct value") as HTMLInputElement;
    expect(input.value).toBe("75000000");                                   // starts from the machine value
    fireEvent.change(input, { target: { value: "twelve crore" } });
    fireEvent.click(screen.getByText("Save correction"));
    expect(await screen.findByText(/enter digits only/)).toBeTruthy();
    fireEvent.change(input, { target: { value: "120,000,000" } });
    fireEvent.click(screen.getByText("Save correction"));
    expect(await screen.findByText(/Choose why the value is wrong/)).toBeTruthy();
    expect(submit).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "wrong_value" } });
    fireEvent.change(screen.getByLabelText("Comment"), { target: { value: "MSE figure was taken" } });
    fireEvent.click(screen.getByText("Save correction"));
    await waitFor(() => expect(submit).toHaveBeenCalled());
    expect(submit).toHaveBeenCalledWith({ target_id: item.requirement_id, action: "correct", after: { value: 120000000, unit: "INR" },
      reason_code: "wrong_value", comment: "MSE figure was taken" }, 3);
  });

  it("blocks a rejection without a reason", async () => {
    const { submit } = setup();
    fireEvent.click(screen.getByText("Reject"));
    fireEvent.click(screen.getByText("Confirm rejection"));
    expect(await screen.findByText(/Choose a reason for rejecting/)).toBeTruthy();
    expect(submit).not.toHaveBeenCalled();
  });

  it("explains a stale edit and reloads instead of overwriting", async () => {
    const stale = vi.fn().mockRejectedValue(new ApiError({ type: "x", title: "Stale", status: 409, code: "E_STALE_VERSION" }));
    const { onChanged } = setup({ submit: stale });
    fireEvent.click(screen.getByText("Approve"));
    expect(await screen.findByText(/Someone changed this item since you opened it/)).toBeTruthy();
    expect(onChanged).toHaveBeenCalled();
  });

  it("is read-only for people who may not review, but still shows history", () => {
    const history: HistoryEntry[] = [{ feedback_id: "f1", organization_id: "o", target_type: "requirement", target_id: item.requirement_id,
      action: "correct", before: null, after: { value: 120000000, unit: "INR" }, reason_code: "wrong_value", comment: null,
      reviewer_id: "u", run_id: null, share_scope: "organization", created_at: "2026-11-15T10:00:00Z", reviewer_name: "Asha Desk" }];
    setup({ canReview: false, history });
    expect(screen.queryByText("Approve")).toBeNull();
    expect(screen.getByText(/can see this review but not change it/)).toBeTruthy();
    expect(screen.getByText(/by Asha Desk/).textContent).toMatch(/120000000 INR/);
    expect(screen.getByText(/Value is wrong/)).toBeTruthy();
  });

  it("shows the machine value and the correction side by side", () => {
    setup({ state: { ...pending, review_status: "corrected", reviewed_value: { value: 120000000, unit: "INR" }, reviewed_by_name: "Asha Desk",
      reviewed_at: "2026-11-15T10:00:00Z" } });
    expect(screen.getByText(item.text)).toBeTruthy();
    expect(screen.getByTestId("corrected-value").textContent).toBe("120000000 INR");
    expect(screen.getByText("Corrected")).toBeTruthy();
  });
});
