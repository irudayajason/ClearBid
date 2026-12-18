"""P3-01 acceptance 7 and 8: kill the real worker mid-parse, restart it, and check it resumes and cleans up.

python experiments/p3_01_kill_test.py --tender <tender id>

Needs the hub in Docker Compose (deploy/compose.yaml) and deploy/.env with TIP_DEV_*, TIP_GPU_WORKER_TOKEN.
The dead worker's lease is expired in the database instead of waiting 5 minutes; lease expiry itself is covered by
apps/api/tests/test_worker_api.py. Results go to experiments/results/P3-01-kill/<timestamp>/.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, run_dir, save  # noqa: E402
from p3_01_acceptance import env  # noqa: E402

COMPOSE = ["docker", "compose", "-f", str(ROOT / "deploy" / "compose.yaml"), "exec", "-T", "db", "psql", "-U", "tip_owner", "-d", "tip", "-tAc"]
WORKDIR = Path(tempfile.gettempdir()) / "tip-worker" / "gpu-worker"


def sql(q: str) -> str:
    return subprocess.run(COMPOSE + [q], capture_output=True, text=True, check=True).stdout.strip()


def start_worker(e: dict, log: Path) -> subprocess.Popen:
    envv = {**os.environ, "TIP_WORKER_TOKEN": e["TIP_GPU_WORKER_TOKEN"], "TIP_HUB_URL": "http://127.0.0.1:8000",
            "TIP_WORKER_NAME": "gpu-worker", "PYTHONPATH": str(ROOT / "intelligence"), "PYTHONIOENCODING": "utf-8"}
    py = ROOT / ".venv" / "Scripts" / "python.exe"
    return subprocess.Popen([str(py), "-u", "-m", "worker", "--loop"], env=envv, cwd=ROOT,
                            stdout=log.open("a", encoding="utf-8"), stderr=subprocess.STDOUT)


def kill(p: subprocess.Popen):
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    p.wait(timeout=30)


def wait_job(job_id: str, until, timeout=900):
    t0 = time.time()
    while time.time() - t0 < timeout:
        row = sql(f"select state, attempt, coalesce(checkpoint->>'next_page','0') from job where id='{job_id}'").split("|")
        if until(row):
            return row
        time.sleep(1)
    raise TimeoutError(f"job {job_id} did not reach the expected state; last {row}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tender", required=True)
    ap.add_argument("--kill-at-page", type=int, default=76)
    a = ap.parse_args()
    e = env()
    out = run_dir("P3-01-kill", {"tender": a.tender, "kill_at_page": a.kill_at_page})
    log = out / "worker.log"
    c = httpx.Client(base_url="http://127.0.0.1:8000/api/v1", timeout=60)
    assert c.post("/auth/login", json={"email": e["TIP_DEV_EMAIL"], "password": e["TIP_DEV_PASSWORD"]}).status_code == 204
    rfp = next(d for d in c.get(f"/tenders/{a.tender}/documents").json() if d["filename"].startswith("RFP"))
    res = {"leftover_before_first_start": sorted(p.name for p in WORKDIR.glob("*")) if WORKDIR.exists() else []}

    w = start_worker(e, log)
    # Drain anything already queued (e.g. a job orphaned by an earlier crash) so the test job runs alone.
    stale = sql("select id from job where state in ('queued','leased','running') order by created_at").split()
    res["stale_jobs_finished"] = [wait_job(j, lambda r: r[0] in ("succeeded", "failed"))[:2] for j in stale]
    res["leftover_after_start"] = sorted(p.name for p in WORKDIR.glob("*"))

    job = c.post(f"/tenders/{a.tender}/jobs", headers={"Idempotency-Key": f"kill-test-{int(time.time())}"},
                 json={"job_type": "parse_document", "document_version_ids": [rfp["document_version_id"]]}).json()
    jid = job["job_id"]
    row = wait_job(jid, lambda r: int(r[2]) >= a.kill_at_page)
    res["checkpoint_next_page_at_kill"] = int(row[2])
    res["work_folder_during_run"] = sorted(p.name for p in WORKDIR.glob("*"))
    kill(w)
    res["state_after_kill"] = sql(f"select state, attempt, checkpoint->>'next_page' from job where id='{jid}'")
    res["work_folder_after_kill"] = sorted(p.name for p in WORKDIR.glob("*"))
    sql(f"update job set lease_expires_at = now() - interval '1 second' where id='{jid}'")

    t0 = time.time()
    killed_run_folders = set(res["work_folder_after_kill"])
    w = start_worker(e, log)
    # The worker wipes its folder during start-up; give it up to 60 s before looking (reading at once races it).
    for _ in range(60):
        if not killed_run_folders & {p.name for p in WORKDIR.glob("*")}:
            break
        time.sleep(1)
    res["killed_run_folder_left_after_restart"] = sorted(killed_run_folders & {p.name for p in WORKDIR.glob("*")})
    final = wait_job(jid, lambda r: r[0] in ("succeeded", "failed"))
    res["resume_seconds"] = round(time.time() - t0, 1)
    kill(w)
    res["final_state"], res["final_attempt"] = final[0], int(final[1])
    m = json.loads(sql(f"select payload->'manifest'->'metrics' from job_result where job_id='{jid}' and outcome='succeeded'") or "{}")
    res["resumed_from_page"] = m.get("resumed_from_page")
    res["resume_parse_seconds"] = m.get("parse_s")
    res["work_folder_after_job"] = sorted(p.name for p in WORKDIR.glob("*"))
    res["acceptance"] = {
        "7_resumed_from_checkpoint_after_kill": res["final_state"] == "succeeded" and res["final_attempt"] == 2
        and res["resumed_from_page"] == res["checkpoint_next_page_at_kill"],
        "8_no_temp_files_after_job": res["work_folder_after_job"] == [] and res["killed_run_folder_left_after_restart"] == [],
    }
    save(out / "kill_test.json", res)
    print(json.dumps(res, indent=1))
    print(out)


if __name__ == "__main__":
    main()
