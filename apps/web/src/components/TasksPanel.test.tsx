import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Task } from "../api/client";

const moveTask = vi.fn().mockResolvedValue({});
vi.mock("../api", () => ({ api: { moveTask: (...a: unknown[]) => moveTask(...a) }, ApiError: class extends Error {} }));
import { TaskList } from "./TasksPanel";

afterEach(cleanup);

const base = { tender_id: "t", tender_title: "BoB DPDP", item_type: "requirement", item_id: "q", created_by_name: "Desk", note: null,
  updated_at: null, row_version: 2 };
const tasks = [
  { ...base, task_id: "k1", title: "Attach turnover certificate", assignee_id: "me", assignee_name: "Priya", due_at: "2026-03-01T12:30:00Z", state: "open", overdue: true },
  { ...base, task_id: "k2", title: "Integrity pact", assignee_id: "other", assignee_name: "Ravi", due_at: null, state: "submitted", overdue: false },
] as Task[];

describe("TaskList", () => {
  it("offers the assignee start and submit, the reviewer approve, and marks overdue work", async () => {
    const me = { user_id: "me", display_name: "Priya", roles: ["bid_desk"], permissions: ["task.assign"] };
    const onChanged = vi.fn();
    render(<MemoryRouter><TaskList tasks={tasks} me={me} showTender onChanged={onChanged} /></MemoryRouter>);
    const [mine, theirs] = screen.getAllByTestId("task-row");
    expect(mine.textContent).toMatch(/Priya \(you\).*overdue.*Open.*Start.*Submit.*Cancel/);
    expect(theirs.textContent).toMatch(/Submitted.*Approve.*Send back/);
    expect(theirs.textContent).not.toMatch(/Start/);
    fireEvent.click(screen.getByText("Start"));
    await waitFor(() => expect(moveTask).toHaveBeenCalledWith("k1", "in_progress", undefined, 2));
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
  });
});
