"""Mock worker (T-305): leases real jobs over the /worker API and answers with fixture results built from the
published contract examples. No AI, no GPU. Lets Team 1 build the whole flow before the real pipeline exists.

Every result is validated against job-result v1 before it is sent; the hub validates again.

TIP_HUB_URL=http://127.0.0.1:8000 TIP_WORKER_TOKEN=... python -m mock_worker [--loop]
"""
import argparse
import copy
import json
import os
import time
import uuid
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from worker.hub_http import HttpHub
from worker.runtime import Worker

CONTRACTS = Path(os.environ.get("TIP_CONTRACTS_DIR", Path(__file__).resolve().parents[2] / "contracts"))
EX = CONTRACTS / "examples"
JOB_TYPES = ["parse_document", "extract_requirements"]


def example(name: str) -> dict:
    return json.loads((EX / f"{name}.example.json").read_text(encoding="utf-8"))


def validator() -> Draft202012Validator:
    reg, target = Registry(), None
    for p in (CONTRACTS / "schemas").glob("*.json"):
        s = json.loads(p.read_text(encoding="utf-8"))
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        if p.name.startswith("job-result"):
            target = s
    return Draft202012Validator(target, registry=reg, format_checker=FormatChecker())


def fixture_output(job: dict) -> dict:
    """CDR for the first document version plus the example requirement, re-keyed to this job's ids."""
    versions = job["input"].get("document_version_ids") or []
    out = {"_components": [{"role": "parser", "name": "mock-worker", "version": "0.1.0", "config_hash": None}]}
    if not versions:
        return out
    v = versions[0]
    cdr = example("canonical-document")
    cdr["document_version_id"] = v
    out["canonical_document"] = cdr
    req = example("extracted-requirement")
    req.update(requirement_id=str(uuid.uuid4()), tender_id=job["tender_id"], run_id=str(uuid.uuid4()))
    for s in req["sources"]:
        s["document_version_id"] = v
    out["requirements"] = [req]
    if job["job_type"] == "extract_requirements":
        second = copy.deepcopy(req)
        second.update(requirement_id=str(uuid.uuid4()), modality="unknown", needs_review=True)
        out["requirements"].append(second)
    return out


def make_handler(hub: HttpHub, val: Draft202012Validator):
    def handle(ctx):
        ctx.report("mock_parse", 0.5)
        ctx.save({"stage": "mock_parse"})
        out = fixture_output(ctx.job)
        probe = hub.build_result(ctx.job["job_id"], ctx.job["attempt"], "succeeded", out, None, {"worker_id": "mock"})
        errs = [e.message for e in val.iter_errors(probe)]
        if errs:
            raise ValueError(f"fixture result breaks job-result v1: {errs[:3]}")
        return out
    return handle


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--name", default=os.environ.get("TIP_WORKER_NAME", "mock-worker"))
    a = ap.parse_args()
    hub = HttpHub(os.environ.get("TIP_HUB_URL", "http://127.0.0.1:8000"), os.environ["TIP_WORKER_TOKEN"])
    h = make_handler(hub, validator())
    w = Worker(hub, a.name, {t: h for t in JOB_TYPES}, heartbeat_s=20, hardware={"gpu": None})
    while True:
        try:
            r = w.run_once()
        except httpx.TransportError as e:       # hub restarting or not up yet: wait and retry in loop mode
            if not a.loop:
                raise
            print("hub unavailable, retrying:", type(e).__name__, flush=True)
            time.sleep(5)
            continue
        if r:
            print("job", r, flush=True)
        elif not a.loop:
            break
        else:
            time.sleep(2)


if __name__ == "__main__":
    main()
