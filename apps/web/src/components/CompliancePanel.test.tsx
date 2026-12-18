import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ComplianceResult, ExtractedRequirement, ProcessingStatus } from "../contracts/generated";

const result = { result_id: "r1", requirement_id: "q1", subject: { type: "product", id: "p1" }, status: "compliant", response_code: "C",
  evidence: [{ document_version_id: "v9", page: 3, quote: "The appliance ships with 32 GB RAM", verification: "verbatim" }],
  remark_draft: "Complied. SecureVault: Datasheet, page 3.", reasoning: "32 gb meets at least 16 gb", confidence: 0.9, needs_review: true,
  review_status: "pending", run_id: "x", row_version: 4, oem_state: "pending", stale: false } as unknown as ComplianceResult;
const reviewResult = vi.fn().mockResolvedValue({ review_status: "approved", row_version: 5 });
const products = vi.fn(async () => [{ product_id: "p1", name: "SecureVault" }]);
vi.mock("../api", () => ({
  api: { complianceResults: vi.fn(async () => [result]), products: () => products(), reviewResult: (...a: unknown[]) => reviewResult(...a),
    contentUrl: (v: string) => `/api/v1/document-versions/${v}/content`, oem: vi.fn(), startMapping: vi.fn(), score: vi.fn(), exportFile: vi.fn() },
  ApiError: class extends Error {},
}));
import { CompliancePanel } from "./CompliancePanel";

afterEach(cleanup);

describe("CompliancePanel", () => {
  it("shows the proposed status with its quote and page, and approves with the row version", async () => {
    const me = { user_id: "u", display_name: "P", roles: ["presales"], permissions: ["compliance.review", "export.create"] };
    const reqs = [{ requirement_id: "q1", text: "The appliance shall have at least 16 GB RAM", category: "technical", sources: [] }] as unknown as ExtractedRequirement[];
    render(<CompliancePanel tenderId="t" me={{ ...me, permissions: [...me.permissions, "analysis.start"] }} reqs={reqs} docs={[]} jobs={[]}
      readOnly={false} linkedFiles={1} onEvidence={vi.fn()} onItem={vi.fn()} onStarted={vi.fn()} />);
    fireEvent.click(await screen.findByText("SecureVault"));
    await waitFor(() => expect(screen.getByTestId("compliance-row")).toBeTruthy());
    const row = screen.getByTestId("compliance-row");
    expect(row.textContent).toMatch(/Complied.*32 GB RAM.*Open page 3.*Not reviewed.*OEM sign-off requested/);
    expect(row.querySelector("a")?.getAttribute("href")).toBe("/api/v1/document-versions/v9/content#page=3");
    expect(screen.queryByText("Score estimate (QCBS)")).toBeNull();               // no price.view permission
    fireEvent.click(screen.getByText("Approve"));
    await waitFor(() => expect(reviewResult).toHaveBeenCalledWith("r1", 4, { action: "approve" }));
    fireEvent.click(screen.getByLabelText("Select for OEM sign-off"));
    expect(screen.getByText(/upload the OEM.s reply to the tender/)).toBeTruthy();
  });

  it("replaces live progress with a visible failure and retry", async () => {
    const props = { tenderId: "t", me: { user_id: "u", display_name: "P", roles: ["presales"], permissions: ["analysis.start"] },
      reqs: [], docs: [], readOnly: false, linkedFiles: 28, onEvidence: vi.fn(), onItem: vi.fn(), onStarted: vi.fn() };
    const job = { job_id: "map1", job_type: "map_compliance", state: "running", progress: .76, message: "980 of 1291 requirements checked" } as ProcessingStatus;
    const { rerender } = render(<CompliancePanel {...props} jobs={[job]} />);
    expect(screen.getByRole("progressbar")).toBeTruthy();
    expect(screen.getByText(/980 of 1291/)).toBeTruthy();
    rerender(<CompliancePanel {...props} jobs={[{ ...job, state: "failed", message: "413 Content Too Large" }]} />);
    expect(screen.getByRole("alert").textContent).toContain("checkpoint size limit");
    expect(screen.getByText("Retry mapping")).toBeTruthy();
    await waitFor(() => expect(screen.queryByText("Loading compliance results…")).toBeNull());
  });
});
