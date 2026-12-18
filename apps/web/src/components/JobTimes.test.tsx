import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ProcessingStatus } from "../contracts/generated";
import { fmtDuration, JobTimes, timing } from "./JobTimes";

const V = "33333333-3333-4333-8333-333333333331";
const job = (p: Partial<ProcessingStatus>): ProcessingStatus => ({
  job_id: crypto.randomUUID(), state: "succeeded", stage: "done", progress: 1, job_type: "parse_document",
  document_version_ids: [V], created_at: "2026-11-29T10:00:00Z", started_at: "2026-11-29T10:00:02Z",
  finished_at: "2026-11-29T10:03:14Z", ...p,
});

describe("job timings (D-008)", () => {
  it("formats durations", () => {
    expect(fmtDuration(42_000)).toBe("42 s");
    expect(fmtDuration(192_000)).toBe("3 min 12 s");
    expect(fmtDuration(2_460_000)).toBe("41 min 00 s");
    expect(fmtDuration(3_900_000)).toBe("1 h 05 min");
  });

  it("shows how long reading and the model check took, and a long wait for the worker", () => {
    render(<JobTimes versionId={V} jobs={[
      job({}),
      job({ job_type: "extract_requirements", created_at: "2026-11-29T10:05:00Z", started_at: "2026-11-29T10:06:00Z",
            finished_at: "2026-11-29T10:44:30Z" }),
      job({ document_version_ids: ["other"], finished_at: "2026-11-29T11:00:00Z" }),
    ]} />);
    expect(screen.getByText("Read").nextSibling?.textContent).toBe("3 min 12 s");
    expect(screen.getByText("Model check").nextSibling?.textContent).toBe("38 min 30 s (waited 1 min 00 s for the worker)");
  });

  it("counts a running job up from when the worker started it", () => {
    const now = Date.parse("2026-11-29T10:01:07Z");
    expect(timing(job({ state: "running", finished_at: null }), now)).toEqual({ text: "1 min 05 s", live: true });
    expect(timing(job({ state: "queued", started_at: null, finished_at: null }), now)?.text).toBe("waiting for the worker, 1 min 07 s");
    expect(timing(job({ state: "failed" }), now)?.text).toBe("failed after 3 min 12 s");
  });

  it("shows nothing for jobs from before timings were recorded", () => {
    const { container } = render(<JobTimes versionId={V} jobs={[job({ started_at: null, finished_at: null })]} />);
    expect(container.innerHTML).toBe("");
  });
});
