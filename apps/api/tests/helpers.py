"""Helpers for tests that play the worker: lease the next job and answer it with chosen items (P4-04 onwards)."""
import copy
import json
import time
import uuid

from conftest import ROOT, worker_client


def ex(name: str) -> dict:
    return json.loads((ROOT / "contracts" / "examples" / f"{name}.example.json").read_text(encoding="utf-8"))


def requirement(tid: str, vid: str, text: str, page: int = 1, subcategory: str | None = None, **kw) -> dict:
    r = ex("extracted-requirement")
    r.update(requirement_id=str(uuid.uuid4()), tender_id=tid, text=text, subcategory=subcategory, attribute=kw.pop("attribute", "obligation.eligibility"),
             normalized=kw.pop("normalized", None), run_id=str(uuid.uuid4()), **kw)
    r["sources"] = [{**r["sources"][0], "document_version_id": vid, "page": page, "quote": text}]
    return r


def cdr(vid: str, pages: int = 1) -> dict:
    c = ex("canonical-document")
    c["document_version_id"] = vid
    return c


def submit(app, org, output: dict, job_type: str | None = None) -> dict:
    """Lease the next job (of job_type, if given) and post a succeeded result with `output`. Returns the job."""
    from worker.hub_http import HttpHub
    w = worker_client(app, org["worker_token"])
    caps = [job_type] if job_type else ["parse_document", "extract_requirements", "reconcile_requirements", "map_compliance"]
    job = w.post("/api/v1/worker/jobs/lease", json={"worker_id": "test", "capabilities": caps}).json()
    assert job and job.get("job_id"), job
    body = HttpHub("http://x", "t").build_result(job["job_id"], job["attempt"], "succeeded", copy.deepcopy(output), None,
                                                 {"worker_id": "w", "started_at": time.time(), "finished_at": time.time()})
    r = w.post(f"/api/v1/worker/jobs/{job['job_id']}/result", json=body)
    assert r.status_code == 202, r.text
    return job
