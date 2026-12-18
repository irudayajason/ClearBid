"""Worker runtime against an in-memory hub that follows the Document 03 job state machine."""
import time

from worker.runtime import LeaseLost, RetryableError, Worker

MAX_ATTEMPTS = 3


class MemoryHub:
    def __init__(self, jobs, lease_s=300.0):
        self.jobs = {j["job_id"]: {**j, "state": "queued", "attempt": 0, "checkpoint": None} for j in jobs}
        self.lease_s, self.results, self.beats = lease_s, [], 0

    def _expire(self):
        now = time.time()
        for j in self.jobs.values():
            if j["state"] in ("leased", "running") and j["expires"] < now:
                j["state"] = "queued" if j["attempt"] < MAX_ATTEMPTS else "failed"

    def lease(self, worker_id, job_types):
        self._expire()
        for j in self.jobs.values():
            if j["state"] == "queued" and j["job_type"] in job_types:
                j.update(state="leased", attempt=j["attempt"] + 1, expires=time.time() + self.lease_s, worker=worker_id)
                return dict(j)
        return None

    def _own(self, job_id, attempt):
        self._expire()
        j = self.jobs[job_id]
        if j["attempt"] != attempt or j["state"] not in ("leased", "running"):
            raise LeaseLost(job_id)     # the real hub answers 409
        return j

    def heartbeat(self, job_id, attempt, stage, progress):
        j = self._own(job_id, attempt)
        j.update(state="running", expires=time.time() + self.lease_s)
        self.beats += 1

    def checkpoint(self, job_id, attempt, data):
        self._own(job_id, attempt)["checkpoint"] = data

    def result(self, job_id, attempt, outcome, output, error, manifest):
        j = self._own(job_id, attempt)
        if outcome == "failed" and error and error.get("retryable") and attempt < MAX_ATTEMPTS:
            j["state"] = "queued"
        else:
            j["state"] = outcome
        self.results.append((job_id, attempt, outcome, output))


JOB = {"job_id": "j1", "job_type": "parse_document"}


def test_success_and_heartbeat():
    hub = MemoryHub([JOB])
    w = Worker(hub, "w1", {"parse_document": lambda ctx: {"pages": 7}}, heartbeat_s=0.01)
    assert w.run_once() == "succeeded"
    assert hub.jobs["j1"]["state"] == "succeeded" and hub.beats >= 1
    assert w.run_once() is None


def test_retryable_requeues_until_three_attempts():
    hub = MemoryHub([JOB])

    def boom(ctx):
        raise RetryableError("model server down")

    w = Worker(hub, "w1", {"parse_document": boom}, heartbeat_s=0.01)
    assert [w.run_once() for _ in range(4)] == ["failed", "failed", "failed", None]
    assert hub.jobs["j1"]["state"] == "failed" and hub.jobs["j1"]["attempt"] == 3


def test_non_retryable_fails_once():
    hub = MemoryHub([JOB])
    w = Worker(hub, "w1", {"parse_document": lambda ctx: 1 / 0}, heartbeat_s=0.01)
    assert w.run_once() == "failed"
    assert hub.jobs["j1"]["state"] == "failed" and hub.jobs["j1"]["attempt"] == 1


def test_checkpoint_resume_after_lease_expiry():
    hub = MemoryHub([JOB], lease_s=0.05)
    seen = []

    def chunks(ctx):
        start = ctx.resume.get("next", 0)
        seen.append(start)
        for i in range(start, 4):
            if i == 2 and start == 0:
                time.sleep(0.2)     # worker stalls without heartbeat; lease expires
            ctx.save({"next": i + 1})
            ctx.report("chunks", (i + 1) / 4)
        return {"chunks": 4}

    w = Worker(hub, "w1", {"parse_document": chunks}, heartbeat_s=10)
    assert w.run_once() == "lease_lost"        # stale attempt cannot write
    assert hub.jobs["j1"]["checkpoint"] == {"next": 2}
    assert Worker(hub, "w2", {"parse_document": chunks}, heartbeat_s=10).run_once() == "succeeded"
    assert seen == [0, 2] and hub.results[-1][1] == 2


def test_a_result_is_retried_when_the_hub_is_busy_and_dropped_when_the_job_is_gone(monkeypatch):
    # A deadlock on the hub (503) or a dropped connection must not lose a finished job; a deleted job (404) is dropped.
    import httpx
    import pytest
    from worker import hub_http
    from worker.runtime import LeaseLost
    monkeypatch.setattr(hub_http.time, "sleep", lambda s: None)
    answers = [503, 500, 202]
    calls = []

    def handler(request):
        calls.append(request.url.path)
        code = answers.pop(0)
        return httpx.Response(code, json={"code": "E_INTERNAL"} if code >= 500 else {"replayed": False})

    hub = hub_http.HttpHub("http://hub", "t")
    hub.c = httpx.Client(base_url="http://hub/api/v1/worker", transport=httpx.MockTransport(handler))
    hub.build_result = lambda *a: {}
    hub.result("j1", 1, "succeeded", {}, None, {})
    assert len(calls) == 3
    answers[:] = [404]
    with pytest.raises(LeaseLost):
        hub.result("j2", 1, "succeeded", {}, None, {})
