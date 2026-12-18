"""Worker runtime (T-104, Document 03 section 11): lease a job, heartbeat, checkpoint, submit one result.

The hub client is an interface so the runtime is tested against an in-memory hub (tests/) until the real
/worker API exists (T-301). Lease 5 minutes, heartbeat 60 seconds, at most 3 attempts.
"""
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable, Protocol

HEARTBEAT_S = 60
LIVE_S = 3.0


def stay_awake():
    """4 Dec 2026: on a Mac, keep the machine from idle sleep while a job runs (a sleeping laptop stops heartbeats and
    loses a long parse). `caffeinate -i -s` ends with the job; on battery with the lid shut macOS still sleeps, and
    the hub then lets this worker keep its job when it wakes, if no other worker took it. TIP_STAY_AWAKE=0 turns it off."""
    if sys.platform != "darwin" or os.environ.get("TIP_STAY_AWAKE", "1") == "0" or not shutil.which("caffeinate"):
        return None
    try:
        return subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None


class RetryableError(Exception):
    """Transient failure, e.g. model server down. The hub re-queues while attempt < 3."""


class LeaseLost(Exception):
    """The hub refused a heartbeat or result: another attempt owns the job now. Stop work, discard output."""


class HubClient(Protocol):
    def lease(self, worker_id: str, job_types: list[str]) -> dict | None: ...
    def heartbeat(self, job_id: str, attempt: int, stage: str, progress: float) -> None: ...
    def checkpoint(self, job_id: str, attempt: int, data: dict) -> None: ...
    def result(self, job_id: str, attempt: int, outcome: str, output: dict | None, error: dict | None, manifest: dict) -> None: ...


@dataclass
class Context:
    """Passed to a handler: resume point plus callbacks."""
    job: dict
    resume: dict
    report: Callable[..., None]          # report(stage, progress, message=None)
    save: Callable[[dict], None]


Handler = Callable[[Context], dict]


class Worker:
    def __init__(self, hub: HubClient, worker_id: str, handlers: dict[str, Handler], heartbeat_s: float = HEARTBEAT_S,
                 hardware: dict | None = None):
        self.hub, self.worker_id, self.handlers = hub, worker_id, handlers
        self.heartbeat_s, self.hardware = heartbeat_s, hardware or {}

    def run_once(self) -> str | None:
        job = self.hub.lease(self.worker_id, list(self.handlers))
        if not job:
            return None
        jid, attempt = job["job_id"], job["attempt"]
        state = {"stage": "start", "progress": 0.0, "message": None, "sent": 0.0}
        stop, lost = threading.Event(), threading.Event()
        send_lock = threading.Lock()

        def push():
            with send_lock:
                state["sent"] = time.time()
                try:
                    self.hub.heartbeat(jid, attempt, state["stage"], state["progress"], message=state["message"])
                except TypeError:            # an older hub client without messages
                    self.hub.heartbeat(jid, attempt, state["stage"], state["progress"])

        def beat():
            while not stop.wait(self.heartbeat_s):
                try:
                    push()
                except LeaseLost:
                    lost.set()
                    return
                except Exception:            # a missed heartbeat is retried on the next beat; the lease allows several
                    pass

        def report(stage: str, progress: float, message: str | None = None):
            if lost.is_set():
                raise LeaseLost(jid)
            state.update(stage=stage, progress=progress, message=message)
            # D-016: live progress. Send at once when the last update is more than LIVE_S old, so the portal can show
            # "window 12 of 40" while a fast API answers several windows a second.
            if time.time() - state["sent"] >= LIVE_S:
                try:
                    push()
                except LeaseLost:
                    lost.set()
                    raise
                except Exception:
                    pass

        def save(data: dict):
            if lost.is_set():
                raise LeaseLost(jid)
            self.hub.checkpoint(jid, attempt, data)

        self.hub.heartbeat(jid, attempt, "start", 0.0)     # leased -> running
        awake = stay_awake()
        t = threading.Thread(target=beat, daemon=True)
        t.start()
        started = time.time()
        manifest = {"worker_id": self.worker_id, "started_at": started, **self.hardware}
        try:
            output = self.handlers[job["job_type"]](Context(job, job.get("checkpoint") or {}, report, save))
            outcome, error = "succeeded", None
        except LeaseLost:
            return "lease_lost"
        except RetryableError as e:
            outcome, output, error = "failed", None, {"code": "RETRYABLE", "retryable": True, "detail": str(e)}
        except Exception as e:          # non-retryable: the job fails, the hub decides
            outcome, output, error = "failed", None, {"code": "HANDLER_ERROR", "retryable": False, "detail": f"{type(e).__name__}: {e}"}
        finally:
            stop.set()
            t.join(timeout=1)
            if awake:
                awake.terminate()
        if lost.is_set():
            return "lease_lost"
        manifest["finished_at"] = time.time()
        try:
            self.hub.result(jid, attempt, outcome, output, error, manifest)
        except LeaseLost:
            return "lease_lost"
        return outcome
