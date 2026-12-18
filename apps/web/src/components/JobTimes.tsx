// D-008: how long each document took, under its name in the documents list. "Read" is the parse with the rules
// (runs after every upload); "Model check" is the local model pass. Times come from the hub: queued at upload,
// started when the worker picked the job up, finished when its result was stored. A running job counts up live.
import { useEffect, useState } from "react";
import type { ProcessingStatus } from "../contracts/generated";

const STEPS: [ProcessingStatus["job_type"], string, string][] = [
  ["parse_document", "Read", "Reading"],
  ["extract_requirements", "Model check", "Model checking"],
];
const LIVE = ["queued", "leased", "running"];

export function fmtDuration(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000));
  if (s < 60) return `${s} s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} min ${String(s % 60).padStart(2, "0")} s`;
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min`;
}

const t = (v?: string | null) => (v ? Date.parse(v) : NaN);

/** The latest job of this type for this document. */
function latest(jobs: ProcessingStatus[], versionId: string, type: ProcessingStatus["job_type"]) {
  return jobs.filter((j) => j.job_type === type && j.document_version_ids?.includes(versionId))
    .sort((a, b) => t(a.created_at) - t(b.created_at)).at(-1);
}

export function timing(j: ProcessingStatus, now: number): { text: string; live: boolean } | null {
  const queued = t(j.created_at), started = t(j.started_at), finished = t(j.finished_at);
  if (LIVE.includes(j.state)) {
    if (j.state === "running" && !Number.isNaN(started)) return { text: fmtDuration(now - started), live: true };
    return Number.isNaN(queued) ? null : { text: `waiting for the worker, ${fmtDuration(now - queued)}`, live: true };
  }
  if (Number.isNaN(started) || Number.isNaN(finished)) return null;
  const wait = started - queued;
  const took = fmtDuration(finished - started);
  const verb = j.state === "succeeded" ? took : `failed after ${took}`;
  return { text: wait >= 10_000 ? `${verb} (waited ${fmtDuration(wait)} for the worker)` : verb, live: false };
}

export function JobTimes({ jobs, versionId }: { jobs: ProcessingStatus[]; versionId: string }) {
  const found = STEPS.map(([type, done, doing]) => ({ j: latest(jobs, versionId, type), done, doing }))
    .filter((x): x is { j: ProcessingStatus; done: string; doing: string } => !!x.j);
  const anyLive = found.some((x) => LIVE.includes(x.j.state));
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!anyLive) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [anyLive]);

  const lines = found.map(({ j, done, doing }) => ({ label: LIVE.includes(j.state) ? doing : done, tm: timing(j, now), id: j.job_id }))
    .filter((x) => x.tm);
  if (!lines.length) return null;
  return (
    <dl className="job-times" aria-label="Processing time">
      {lines.map((x) => (
        <div key={x.id}>
          <dt>{x.label}</dt>
          <dd className={x.tm!.live ? "num live" : "num"}>{x.tm!.text}</dd>
        </div>
      ))}
    </dl>
  );
}
