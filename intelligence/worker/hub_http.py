"""HTTP client for the hub's /worker API (contracts/openapi.yaml). Turns runtime calls into contract payloads.

A handler's output may carry "_components" (run-manifest components); everything else is merged into job-result.
"""
import hashlib
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .runtime import LeaseLost


def _iso(ts: float | None = None) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat().replace("+00:00", "Z") if ts else \
        datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class HttpHub:
    def __init__(self, base_url: str, token: str, timeout: float = 30):
        self.c = httpx.Client(base_url=base_url.rstrip("/") + "/api/v1/worker", timeout=timeout,
                              headers={"Authorization": f"Bearer {token}"})
        self._jobs: dict[str, dict] = {}

    def _check(self, r: httpx.Response):
        # 404: the job is gone (its tender was deleted); like a lost lease, the work is dropped.
        if r.status_code in (404, 409, 410):
            raise LeaseLost(r.json().get("code"))
        r.raise_for_status()

    def lease(self, worker_id, job_types):
        r = self.c.post("/jobs/lease", json={"worker_id": worker_id, "capabilities": job_types})
        self._check(r)
        if r.status_code == 204:
            return None
        job = r.json()
        self._jobs[job["job_id"]] = job
        return job

    def heartbeat(self, job_id, attempt, stage, progress, message=None):
        self._check(self.c.post(f"/jobs/{job_id}/heartbeat", json={
            "job_id": job_id, "state": "running", "stage": stage or "start", "progress": max(0.0, min(1.0, progress)),
            "message": message, "worker_id": None, "updated_at": _iso()}))

    def ai_config(self) -> dict | None:
        """D-016: the AI provider chosen in the portal, with its key. None from a hub that predates it."""
        r = self.c.get("/ai-config")
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()

    def checkpoint(self, job_id, attempt, data):
        self._check(self.c.put(f"/jobs/{job_id}/checkpoint", json=data))

    def download(self, version_id: str, dest: Path) -> Path:
        """Contract 1.1.0 (D-001). Streams the original bytes and checks them against the hub's SHA-256."""
        h = hashlib.sha256()
        with self.c.stream("GET", f"/document-versions/{version_id}/content") as r:
            if r.status_code in (409, 410):
                raise LeaseLost(f"download {version_id}: {r.status_code}")
            r.raise_for_status()
            expected = r.headers.get("x-content-sha256")
            with dest.open("wb") as f:
                for chunk in r.iter_bytes():
                    h.update(chunk)
                    f.write(chunk)
        if expected and h.hexdigest() != expected:
            raise ValueError(f"download {version_id}: SHA-256 mismatch")
        return dest

    def canonical(self, version_id: str) -> dict:
        """Contract 1.5.0 (D-005): the stored parse of a version this worker's current job lists."""
        r = self.c.get(f"/document-versions/{version_id}/canonical")
        if r.status_code in (409, 410):
            raise LeaseLost(f"canonical {version_id}: {r.status_code}")
        self._check(r)
        return r.json()

    def build_result(self, job_id, attempt, outcome, output, error, manifest) -> dict:
        job = self._jobs.get(job_id, {})
        output = dict(output or {})
        comps = output.pop("_components", [])
        metrics = output.pop("_metrics", {})
        run_id = output.pop("_run_id", None) or str(uuid.uuid4())
        body = {"job_id": job_id, "attempt": attempt, "outcome": outcome,
                "manifest": {"run_id": run_id, "job_id": job_id, "started_at": _iso(manifest.get("started_at")),
                             "finished_at": _iso(manifest.get("finished_at")), "pack_version": job.get("pack_version", "0.1.0"),
                             "components": comps, "hardware": {"worker_id": manifest["worker_id"], "gpu": manifest.get("gpu"),
                                                               "vram_mb": manifest.get("vram_mb"), "ram_mb": manifest.get("ram_mb")},
                             "metrics": metrics}, **output}
        if error:
            body["error"] = {"type": "https://tender-platform.local/errors/job", "title": "Job failed", "status": 500,
                             "code": error.get("code", "E_INTERNAL"), "detail": error.get("detail"), "trace_id": None,
                             "retryable": bool(error.get("retryable")), "errors": []}
        return body

    def result(self, job_id, attempt, outcome, output, error, manifest):
        # A result is idempotent on the hub (a replay is accepted), so a busy database (503), a server error or a dropped
        # connection is retried a few times rather than losing minutes of model work.
        body = self.build_result(job_id, attempt, outcome, output, error, manifest)
        for wait in (2, 5, 15, None):
            try:
                r = self.c.post(f"/jobs/{job_id}/result", json=body)
            except httpx.TransportError:
                if wait is None:
                    raise
                time.sleep(wait)
                continue
            if r.status_code < 500 or wait is None:
                break
            time.sleep(wait)
        if r.status_code == 422:
            raise ValueError(f"hub rejected result: {r.json().get('errors')}")
        self._check(r)
