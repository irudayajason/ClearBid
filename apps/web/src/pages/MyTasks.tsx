// My tasks (P6b, D-013, FR-20): what is assigned to me across tenders, and - for reviewers - what waits for a decision.
import { useCallback, useEffect, useState } from "react";
import { api, type Me } from "../api";
import type { Task } from "../api/client";
import { TaskList } from "../components/TasksPanel";

export function MyTasks({ me }: { me: Me }) {
  const [mine, setMine] = useState<Task[] | null>(null);
  const [review, setReview] = useState<Task[]>([]);
  const load = useCallback(async () => {
    const m = await api.tasks({ assignee: "me" });
    setMine(m.filter((t) => !["approved", "cancelled"].includes(t.state)));
    if (me.permissions.includes("task.assign")) setReview(await api.tasks({ state: "submitted" }));
  }, [me.permissions]);
  useEffect(() => { load(); }, [load]);
  return (
    <main className="page-pad">
      <h1>My tasks</h1>
      {mine === null ? <p className="quiet-text">Loading…</p> : <TaskList tasks={mine} me={me} showTender onChanged={load} />}
      {me.permissions.includes("task.assign") && (
        <section className="checks">
          <h2>Waiting for your review</h2>
          <TaskList tasks={review} me={me} showTender onChanged={load} />
        </section>
      )}
    </main>
  );
}
