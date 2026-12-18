// Tasks (P6b, D-013, FR-20, Document 07 section 6). Assign several items to one person with one due date in one
// action; the assignee starts and submits, a reviewer approves or sends it back with a reason. Overdue work is marked.
import { useCallback, useEffect, useMemo, useState } from "react";
import { Segmented } from "./ui";
import { Link } from "react-router-dom";
import { api, ApiError, type Me } from "../api";
import type { Task, TaskState, User } from "../api/client";
import type { ChecklistItem, ExtractedRequirement } from "../contracts/generated";
import { fmtDate } from "../pages/Tenders";

export const TASK_LABEL: Record<string, string> = { open: "Open", in_progress: "In progress", submitted: "Submitted", approved: "Approved",
  rejected: "Sent back", reopened: "Reopened", cancelled: "Cancelled" };
// What each person may do next: the assignee works, a reviewer (who assigns) decides.
const ASSIGNEE: Partial<Record<TaskState, [TaskState, string][]>> = { open: [["in_progress", "Start"], ["submitted", "Submit"]],
  in_progress: [["submitted", "Submit"]], rejected: [["in_progress", "Rework"]], reopened: [["in_progress", "Start again"]] };
const REVIEWER: Partial<Record<TaskState, [TaskState, string][]>> = { submitted: [["approved", "Approve"], ["rejected", "Send back"]],
  approved: [["reopened", "Reopen"]], open: [["cancelled", "Cancel"]], in_progress: [["cancelled", "Cancel"]] };

export function TaskList({ tasks, me, showTender, onChanged }: { tasks: Task[]; me: Me; showTender?: boolean; onChanged: () => void }) {
  const [err, setErr] = useState<string | null>(null);
  const reviewer = me.permissions.includes("task.assign");
  async function move(t: Task, to: TaskState) {
    setErr(null);
    const comment = ["rejected", "reopened", "cancelled"].includes(to) ? window.prompt("Why?") ?? "" : undefined;
    if (comment === "") return;
    try {
      await api.moveTask(t.task_id, to, comment, t.row_version);
      onChanged();
    } catch (e) {
      setErr(e instanceof ApiError ? e.problem.title : String(e));
    }
  }
  if (tasks.length === 0) return <p className="quiet-text">No tasks.</p>;
  return (
    <>
      {err && <p className="error small">{err}</p>}
      <table className="checks-table task-table">
        <thead><tr><th>Task</th>{showTender && <th>Tender</th>}<th>Assigned to</th><th>Due</th><th>State</th><th /></tr></thead>
        <tbody>
          {tasks.map((t) => {
            const mine = t.assignee_id === me.user_id;
            const acts = [...(mine ? ASSIGNEE[t.state] ?? [] : []), ...(reviewer ? REVIEWER[t.state] ?? [] : [])];
            return (
              <tr key={t.task_id} data-testid="task-row" className={t.overdue ? "overdue" : ""}>
                <td>{t.title}</td>
                {showTender && <td><Link to={`/tenders/${t.tender_id}?tab=tasks`}>{t.tender_title}</Link></td>}
                <td>{t.assignee_name}{mine && <span className="quiet-text small"> (you)</span>}</td>
                <td>{t.due_at ? <span className={t.overdue ? "mod-mandatory" : ""}>{fmtDate(t.due_at)}{t.overdue ? " · overdue" : ""}</span> : <span className="quiet-text">None</span>}</td>
                <td>{TASK_LABEL[t.state]}</td>
                <td className="right">{acts.map(([to, label]) => <button key={to} className="small-btn" onClick={() => move(t, to)}>{label}</button>)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </>
  );
}

export function TasksPanel({ tenderId, me, reqs, checklist }: { tenderId: string; me: Me; reqs: ExtractedRequirement[]; checklist: ChecklistItem[] }) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [picked, setPicked] = useState<Record<string, string>>({});
  const [assignee, setAssignee] = useState("");
  const [due, setDue] = useState("");
  const [filter, setFilter] = useState("mandatory");
  const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(async () => {
    const [t, u] = await Promise.all([api.tasks({ tender_id: tenderId }), api.users()]);
    setTasks(t);
    setUsers(u.filter((x) => x.is_active));
  }, [tenderId]);
  useEffect(() => { load(); }, [load]);
  const taken = useMemo(() => new Set(tasks.filter((t) => t.state !== "cancelled").map((t) => t.item_id)), [tasks]);
  const items = useMemo(() => [
    ...checklist.filter((c) => c.status !== "done" && c.status !== "not_applicable").map((c) => ({ type: "checklist_item", id: c.checklist_item_id, label: `Checklist: ${c.name}` })),
    ...reqs.filter((r) => filter === "all" || r.modality === "mandatory").filter((r) => r.review_status === "pending")
      .map((r) => ({ type: "requirement", id: r.requirement_id, label: r.text.slice(0, 160) })),
  ].filter((i) => !taken.has(i.id)).slice(0, 300), [checklist, reqs, filter, taken]);
  const count = Object.keys(picked).length;

  async function assign() {
    setMsg(null);
    try {
      const made = await api.createTasks({ tender_id: tenderId, assignee_id: assignee, due_at: due ? new Date(`${due}T18:00:00+05:30`).toISOString() : null,
        items: Object.entries(picked).map(([id, type]) => ({ type, id })) });
      setPicked({});
      setMsg(`${made.length} task(s) assigned.`);
      await load();
    } catch (e) {
      setMsg(e instanceof ApiError ? e.problem.title : String(e));
    }
  }
  return (
    <div className="tasks">
      <div className="conflicts-head"><div><h2>Tasks</h2>
        <p className="quiet-text">Who does what by when. Pick items, choose a person and a date, and assign them in one go.</p></div></div>
      <TaskList tasks={tasks} me={me} onChanged={load} />
      {me.permissions.includes("task.assign") && (
        <section className="checks" aria-label="Assign work">
          <h3>Assign work</h3>
          <div className="moves">
            <Segmented label="Items to show" size="sm" value={filter} onChange={setFilter} options={[
              { value: "mandatory", label: "Mandatory and checklist" }, { value: "all", label: "Everything not reviewed" }]} />
            <label className="field"><span>Assign to</span><select value={assignee} onChange={(e) => setAssignee(e.target.value)} aria-label="Assign to">
              <option value="">Choose a person</option>{users.map((u) => <option key={u.user_id} value={u.user_id}>{u.display_name}</option>)}</select></label>
            <label className="field"><span>Due</span><input type="date" value={due} onChange={(e) => setDue(e.target.value)} aria-label="Due date" /></label>
            <button className="primary" disabled={!count || !assignee} onClick={assign}>Assign {count || ""} item(s)</button>
          </div>
          {msg && <p className="calm">{msg}</p>}
          <ul className="pick-list">
            {items.map((i) => (
              <li key={i.id}><button type="button" className={`pick${picked[i.id] ? " on" : ""}`} aria-pressed={!!picked[i.id]}
                onClick={() => setPicked((p) => { const n = { ...p }; if (n[i.id]) delete n[i.id]; else n[i.id] = i.type; return n; })}>
                <span className="pick-tick" aria-hidden="true">{picked[i.id] ? "✓" : ""}</span><span className="pick-text">{i.label}</span></button></li>
            ))}
            {items.length === 0 && <li className="quiet-text">Nothing left to assign.</li>}
          </ul>
        </section>
      )}
    </div>
  );
}
