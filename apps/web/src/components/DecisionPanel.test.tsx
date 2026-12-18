import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Brief, Transitions } from "../api/client";

const tr: Transitions = { state: "go_no_go_pending", row_version: 3, read_only: false, history: [],
  allowed: [{ to_state: "in_preparation", label: "Record the go/no-go decision", permitted: true, blocked_by: [], via: "decision" }] };
const brief = {
  tender: {}, deadlines: [{ field: "submission_at", label: "Submission", at: "2026-03-15T09:30:00Z", days_left: -2, passed: true }],
  eligibility: { assessed_on: "2026-03-15", counts: { met: 1, not_met: 1, data_not_found: 0, needs_review: 0 }, items: [
    { requirement_id: "q1", text: "Average turnover of Rs. 12 crore", check: "turnover", status: "not_met", threshold: "Rs. 12 crore",
      company_value: "Rs. 8 crore (average of 3 year(s))", evidence_ids: [], reason: "Average turnover Rs. 8 crore against Rs. 12 crore required.",
      mandatory: true, disqualifying: true, page: 77, document_version_id: null }] },
  conflicts: { open: 0, critical_open: 0, total: 1 }, checklist: { total: 4, done: 4 },
  reviews: { total: 10, reviewed: 9, pending_mandatory: 1, disqualifying: 2 }, amendments: { open: 0, total: 0 },
  blockers: [{ kind: "eligibility", text: "Not met: Average turnover of Rs. 12 crore", ref: "q1" }], gaps: [], score_estimate: null, decisions: [],
} as unknown as Brief;
const decide = vi.fn().mockResolvedValue({ decision_id: "d", tender: { state: "in_preparation" } });
vi.mock("../api", () => ({
  api: { transitions: vi.fn(async () => tr), brief: vi.fn(async () => brief), decide: (...a: unknown[]) => decide(...a), transition: vi.fn() },
  ApiError: class extends Error {},
}));
import { DecisionPanel } from "./DecisionPanel";

afterEach(cleanup);

describe("DecisionPanel", () => {
  it("shows blockers and the eligibility result, and asks for an override reason before a go", async () => {
    const onTender = vi.fn();
    const me = { user_id: "m", display_name: "M", roles: ["manager"], permissions: ["decision.record", "tender.view"] };
    render(<MemoryRouter><DecisionPanel tenderId="t" me={me} onTender={onTender} onItem={vi.fn()} onGo={vi.fn()} /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText("Not met: Average turnover of Rs. 12 crore")).toBeTruthy());
    expect(screen.getByTestId("elig-row").textContent).toMatch(/Rs\. 8 crore.*Not met/);
    expect(screen.getByText(/passed 2 day\(s\) ago/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Rationale"), { target: { value: "Strategic account" } });
    fireEvent.change(screen.getByLabelText("Override reason"), { target: { value: "Consortium partner covers turnover" } });
    fireEvent.click(screen.getByText("Record go"));
    await waitFor(() => expect(decide).toHaveBeenCalledWith("t", "go", "Strategic account", "Consortium partner covers turnover"));
    await waitFor(() => expect(onTender).toHaveBeenCalled());
  });
});
