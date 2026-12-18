"""Real document worker (P3-01). Runs on the GPU laptop, natively, and talks to the hub only through /api/v1/worker.

TIP_HUB_URL=http://127.0.0.1:8000 TIP_WORKER_TOKEN=... python -m worker [--loop] [--device auto|cuda|cpu]

Handles parse_document: download the version (lease-bound, D-001), parse it (docintel.pipeline), submit the CDR.
In the same result, because the parse is still in memory and workers have no endpoint to read a stored CDR (KI-16):
GeM bid documents also yield their metadata fields (docintel.gem_fields, P3-02), and every document yields
rule-based requirement candidates (docintel.obligations, first P4 step). A corrigendum or addendum also yields its
amendments (docintel.corrigendum, P4-04, D-010); the hub links them to the requirements they touch.

Handles extract_requirements (P4-01, D-005): read the stored parse and the PDF, run the rules and the local model pass
(aiengine.extract, Gemma 4 E4B via Ollama) over every window, and return the merged set for each document. A checkpoint
is saved after every window, so a restarted job carries on where it stopped.
P4-03 (D-007): both jobs also return the bid checklist found in the document (docintel.checklist). The model's answers
can be cached on disk with TIP_ANSWER_CACHE=<folder> (off by default: the cache holds quotes from tender text, so it is
the one thing that outlives a job; delete the folder when done).
Temporary files are deleted after every job, whatever the outcome. Each worker has its own work folder, wiped at
start-up, so a killed worker leaves no tender copies behind once it restarts.
"""
import argparse
import os
import shutil
import tempfile
import time
import uuid
from importlib.metadata import version
from pathlib import Path

import httpx

import pdfplumber

from aiengine import extract as model_pass
from aiengine import pack
from aiengine.llm import OllamaAdapter
from aiengine.windows import units, windows
from datetime import datetime, timezone

from docintel import checklist, compliance, corrigendum, fastlane, gem_fields, obligations, reconcile, regression
from docintel.pipeline import check_texts, mark_ocr_sources, ocr_page_numbers, page_texts, parse_pdf
from worker.aiconfig import AIRouter
from worker.hub_http import HttpHub
from worker.runtime import Context, Worker

JOB_TYPES = ["triage_document", "parse_document", "extract_requirements", "reconcile_requirements", "map_compliance", "evaluate_pack"]


def hardware() -> dict:
    hw = {"gpu": None, "vram_mb": None, "ram_mb": None}
    try:
        import psutil
        hw["ram_mb"] = psutil.virtual_memory().total // 2**20
    except ImportError:
        pass
    try:
        import torch
        if torch.cuda.is_available():
            hw["gpu"] = torch.cuda.get_device_name(0)
            hw["vram_mb"] = torch.cuda.get_device_properties(0).total_memory // 2**20
    except ImportError:
        pass
    return hw


def components(cdr: dict) -> list[dict]:
    out = [{"role": "parser", "name": cdr["parser"]["name"], "version": cdr["parser"]["version"],
            "config_hash": cdr["parser"]["config_hash"]},
           {"role": "coverage_guard", "name": "pdfplumber", "version": version("pdfplumber"), "config_hash": None}]
    return out


def region_reader(doc):
    """region_text(page, bbox): the PDF text layer inside a box (2 pt margin), for in-box quote checks."""
    def region(page, bbox):
        pg = doc.pages[page - 1]
        x0, top, x1, bottom = bbox
        return pg.crop((max(0, x0 - 2), max(0, top - 2), min(pg.width, x1 + 2), min(pg.height, bottom + 2))).extract_text() or ""
    return region


def _choose(source, purpose: str):
    """D-016: an AIRouter picks the portal's provider for this purpose; a plain adapter (tests) is used as it is."""
    return source.pick(purpose) if hasattr(source, "pick") else source


def make_extract_handler(hub: HttpHub, llm_source, workdir: Path | None = None, cache=None):
    def handle(ctx: Context) -> dict:
        llm = _choose(llm_source, "extraction")
        if llm is None:
            raise ValueError("No model is set up for the requirement check. Choose one under Administration > AI provider.")
        who = "the AI service" if getattr(llm, "name", "ollama") != "ollama" else "the local model"
        ids = ctx.job["input"].get("document_version_ids") or []
        tender_id = ctx.job.get("tender_id")
        if not ids or not tender_id:
            raise ValueError("extract_requirements needs a tender and at least one document version")
        if workdir is not None:
            Path(workdir).mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="tip-job-", dir=workdir))
        run_id = str(uuid.uuid4())
        state = dict(ctx.resume or {})                      # {version id: {window index: raw answer}}
        reqs, chk, metrics = [], [], {"documents": {}}
        ocr: dict[str, set[int]] = {}
        try:
            for d, vid in enumerate(ids):
                ctx.report("download", d / len(ids))
                cdr = hub.canonical(vid)
                ocr[vid] = ocr_page_numbers(cdr)
                pdf = hub.download(vid, tmp / f"{d}.pdf")
                texts = check_texts(pdf, cdr)
                with pdfplumber.open(pdf) as doc:
                    region = region_reader(doc)
                    rule_items, rstats = obligations.extract(cdr, texts, tender_id, run_id, region_text=region)
                    gem = []
                    if gem_fields.is_gem_bid(cdr):
                        gem = gem_fields.extract(cdr, texts, tender_id, run_id)
                        for g in gem:
                            g["found_by"] = ["gem_fields"]
                    wins = windows(units(cdr))

                    def saved(i, done, vid=vid, d=d, n=len(wins)):
                        state[vid] = done
                        ctx.save(state)
                        found = sum(len(a.get("items") or []) for a in done.values())
                        doc = f"document {d + 1} of {len(ids)}, " if len(ids) > 1 else ""
                        ctx.report("model", (d + len(done) / max(n, 1)) / len(ids),
                                   f"{who}: {doc}window {len(done)} of {n}, {found} candidate items so far")
                    items, mstats = model_pass.extract(pack.llm_for(llm), cdr, texts, tender_id, run_id, wins, rule_items, region_text=region,
                                                       done=state.get(vid), on_window=saved, cache=cache)
                    found, cstats = checklist.extract(cdr, texts, tender_id, run_id, region_text=region, gem_items=gem)
                reqs += gem + items
                chk += found
                metrics["documents"][vid] = {"rules": rstats, "model": mstats, "gem_fields": len(gem), "checklist": cstats}
            mark_ocr_sources([reqs, chk], ocr)
            out = {"requirements": reqs, "checklist": chk, "_run_id": run_id, "_metrics": metrics,
                   "_components": [{"role": "extractor", "name": "obligations", "version": obligations.VERSION, "config_hash": None},
                                   {"role": "llm", "name": getattr(llm, "model", "model"), "version": model_version(llm), "config_hash": None},
                                   {"role": "extractor", "name": "model_pass", "version": model_pass.VERSION, "config_hash": None},
                                   {"role": "extractor", "name": "checklist", "version": checklist.VERSION, "config_hash": None}]}
            return out
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return handle


def make_reconcile_handler(hub: HttpHub, workdir: Path | None = None):
    """P4-02, D-006: compare the GeM bid's fields with what the other documents of the tender say. No model."""
    def handle(ctx: Context) -> dict:
        ids = ctx.job["input"].get("document_version_ids") or []
        tender_id = ctx.job.get("tender_id")
        if not ids or not tender_id:
            raise ValueError("reconcile_requirements needs a tender and its document versions")
        if workdir is not None:
            Path(workdir).mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="tip-job-", dir=workdir))
        run_id = str(uuid.uuid4())
        gem, others, opened = [], [], []
        ocr: dict[str, set[int]] = {}
        try:
            for d, vid in enumerate(ids):
                ctx.report("read", d / len(ids))
                cdr = hub.canonical(vid)
                ocr[vid] = ocr_page_numbers(cdr)
                pdf = hub.download(vid, tmp / f"{d}.pdf")
                texts = check_texts(pdf, cdr)
                if gem_fields.is_gem_bid(cdr):
                    gem += gem_fields.extract(cdr, texts, tender_id, run_id)
                else:
                    doc = pdfplumber.open(pdf)
                    opened.append(doc)
                    others.append((vid, units(cdr), texts, region_reader(doc)))
            ctx.report("compare", 0.9)
            conflicts, checks = reconcile.reconcile(gem, others, tender_id) if gem else ([], [])
            mark_ocr_sources(conflicts, ocr)
            return {"conflicts": conflicts, "_run_id": run_id,
                    "_metrics": {"checks": checks, "gem_bid_found": bool(gem), "documents_compared": len(others)},
                    "_components": [{"role": "reconciler", "name": "reconcile", "version": "0.1.0", "config_hash": None}]}
        finally:
            for doc in opened:
                doc.close()
            shutil.rmtree(tmp, ignore_errors=True)
    return handle


def compliance_model(source):
    llm = pack.llm_for(_choose(source, "compliance"))
    if not isinstance(llm, OllamaAdapter):
        return llm
    preferred = os.environ.get("TIP_COMPLIANCE_MODEL")
    candidates = [preferred] if preferred else [llm.model, "gemma2:2b", "qwen2.5:7b"]
    for model in dict.fromkeys(candidates):
        try:
            response = httpx.post(f"{llm.url}/api/show", json={"model": model}, timeout=3)
        except httpx.RequestError:
            return None
        if response.is_success:
            if model == llm.model:
                return llm
            local = OllamaAdapter(model, url=llm.url, timeout=min(llm.timeout, 120), think=None)
            local.DEFAULTS = dict(llm.DEFAULTS)
            return local
    return None


def make_compliance_handler(hub: HttpHub, llm_source, workdir: Path | None = None):
    """P5, D-012: judge each requirement against the passages the hub retrieved from the subject's documents. Numbers
    are compared by code first; the local model judges the rest and must quote a passage that is found on its page."""
    def handle(ctx: Context) -> dict:
        llm = compliance_model(llm_source)
        inp = ctx.job["input"]
        opts = inp.get("options") or {}
        items, subject = opts.get("items") or [], opts.get("subject")
        if not ctx.job.get("tender_id") or not subject:
            raise ValueError("map_compliance needs a tender, a subject and the items to map")
        if workdir is not None:
            Path(workdir).mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="tip-job-", dir=workdir))
        run_id = (ctx.resume or {}).get("_run_id") or str(uuid.uuid4())
        state = {k: v for k, v in (ctx.resume or {}).items() if k != "_run_id"}
        try:
            texts, ocr = {}, {}
            for d, vid in enumerate(inp.get("document_version_ids") or []):
                ctx.report("read", 0.05 * d / max(len(inp["document_version_ids"]), 1))
                cdr = hub.canonical(vid)
                texts[vid] = check_texts(hub.download(vid, tmp / f"{d}.pdf"), cdr)
                ocr[vid] = ocr_page_numbers(cdr)
            subj = {"type": subject["type"], "id": subject["id"]}
            batch = {}
            completed = sum(it["requirement_id"] in state for it in items)
            ctx.report("map", 0.05 + 0.95 * completed / max(len(items), 1), f"{completed} of {len(items)} requirements checked")
            for it in items:
                rid = it["requirement_id"]
                if rid in state:
                    continue
                state[rid] = batch[rid] = compliance.assess(it, subj, subject.get("name") or "Our offer", texts, llm, run_id)
                mark_ocr_sources(batch[rid], ocr)
                if len(batch) == 20:
                    ctx.save({"_map_batch": batch, "_run_id": run_id, "_attempt": ctx.job.get("attempt")})
                    batch = {}
                completed += 1
                ctx.report("map", 0.05 + 0.95 * completed / len(items), f"{completed} of {len(items)} requirements checked")
            if batch:
                ctx.save({"_map_batch": batch, "_run_id": run_id, "_attempt": ctx.job.get("attempt")})
            results = [state[it["requirement_id"]] for it in items]
            by = {}
            for r in results:
                key = f"{r.pop('_decided_by', 'none')}:{r['status']}"
                by[key] = by.get(key, 0) + 1
            return {"compliance_results": results, "_run_id": run_id, "_metrics": {"items": len(items), "decided_by": by,
                    "model_available": llm is not None},
                    "_components": [{"role": "mapper", "name": "compliance", "version": compliance.VERSION, "config_hash": None},
                                    {"role": "llm", "name": getattr(llm, "model", "model"), "version": model_version(llm), "config_hash": None}]}
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return handle


def with_pack(handler):
    """D-014: run a job with the settings of the pack the hub attached to it (input.options.pack), then restore them."""
    def handle(ctx: Context) -> dict:
        with pack.applied(((ctx.job.get("input") or {}).get("options") or {}).get("pack")):
            return handler(ctx)
    return handle


def make_evaluate_handler(hub: HttpHub, workdir: Path | None = None):
    """P7, D-014: run the rule extractor with a candidate pack's settings on every regression case's document and
    report which cases pass. The hub stores the result as the pack's gate."""
    def handle(ctx: Context) -> dict:
        opts = (ctx.job.get("input") or {}).get("options") or {}
        cases = opts.get("cases") or []
        if workdir is not None:
            Path(workdir).mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="tip-job-", dir=workdir))
        run_id = str(uuid.uuid4())
        items = {}
        try:
            with pack.applied(opts.get("pack")):
                vids = sorted({c["document_version_id"] for c in cases})
                for d, vid in enumerate(vids):
                    ctx.report("rules", d / max(len(vids), 1))
                    cdr = hub.canonical(vid)
                    pdf = hub.download(vid, tmp / f"{d}.pdf")
                    texts = check_texts(pdf, cdr)
                    with pdfplumber.open(pdf) as doc:
                        items[vid], _ = obligations.extract(cdr, texts, ctx.job.get("tender_id") or str(uuid.uuid4()), run_id,
                                                            region_text=region_reader(doc))
            gate = regression.evaluate(items, cases)
            gate.update(pack_id=opts.get("pack_id"), case_ids=sorted(c["case_id"] for c in cases))
            return {"_run_id": run_id, "_metrics": {"gate": gate},
                    "_components": [{"role": "extractor", "name": "obligations", "version": obligations.VERSION, "config_hash": None}]}
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return handle


def model_version(llm) -> str:
    if llm is not None and getattr(llm, "name", "ollama") != "ollama":
        return llm.version()
    try:
        return f"ollama {llm.version()}"
    except Exception:          # the version is a record, not a reason to fail a 20-minute job
        return "unknown"


def make_triage_handler(hub: HttpHub, llm_source, workdir: Path | None = None):
    """D-016, the upload fast lane: the first pages' text layer only, in seconds. Type and facts by code; one AI summary
    when a model is switched on for summaries. A failed summary never fails the job: the facts still go back."""
    def handle(ctx: Context) -> dict:
        ids = ctx.job["input"].get("document_version_ids") or []
        if len(ids) != 1:
            raise ValueError(f"triage_document expects exactly one document version, got {len(ids)}")
        if workdir is not None:
            Path(workdir).mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="tip-job-", dir=workdir))
        run_id = str(uuid.uuid4())
        try:
            ctx.report("download", 0.05, "fetching the file")
            pdf = hub.download(ids[0], tmp / "document.pdf")
            ctx.report("sort", 0.2, "reading the first pages")
            texts, total = fastlane.read_first_pages(pdf)
            name = (ctx.job.get("input") or {}).get("options", {}).get("filename", "")
            dtype, why = fastlane.detect_type(texts, name)
            facts = fastlane.facts(texts) if dtype in (None, "bid_document") else []
            basis = "rules" if dtype else "none"
            summary, note = None, None
            llm = _choose(llm_source, "summaries")
            has_text = sum(len(t.strip()) for t in texts.values()) > 200
            if llm is not None and has_text:
                ctx.report("summary", 0.5, "writing a short AI summary")
                try:
                    s, guess = fastlane.ai_summary(llm, texts)
                    if s:
                        summary = {**s, "provider": getattr(llm, "provider", "ollama"), "model": getattr(llm, "model", "model"),
                                   "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}
                    if not dtype and guess:          # the model is asked only when no rule fits; marked as such
                        dtype, basis, why = guess, "model", "no rule fitted; suggested by the AI summary"
                except Exception as e:
                    note = f"AI summary not available: {str(e)[:200]}"
            elif llm is None:
                note = "AI summaries are switched off"
            elif not has_text:
                note = "No text layer on the first pages (scanned?); the full read will use OCR"
            out = {"document_summary": {"document_version_id": ids[0], "tender_id": ctx.job.get("tender_id"), "pages_total": total,
                                        "pages_read": len(texts), "detected_type": dtype, "type_basis": basis, "type_reason": why,
                                        "facts": facts, "ai_summary": summary, "ai_note": note, "run_id": run_id},
                   "_run_id": run_id, "_metrics": {"pages_read": len(texts), "facts": len(facts), "summary": bool(summary)},
                   "_components": [{"role": "triage", "name": "fastlane", "version": fastlane.VERSION, "config_hash": None}]}
            if summary:
                out["_components"].append({"role": "llm", "name": summary["model"], "version": model_version(llm), "config_hash": None})
            return out
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return handle


def make_parse_handler(hub: HttpHub, device: str, workdir: Path | None = None):
    def handle(ctx: Context) -> dict:
        ids = ctx.job["input"].get("document_version_ids") or []
        if len(ids) != 1:
            raise ValueError(f"parse_document expects exactly one document version, got {len(ids)}")
        if workdir is not None:              # it can vanish after start-up (temp cleaners); never fail a job for that
            Path(workdir).mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="tip-job-", dir=workdir))
        try:
            ctx.report("download", 0.02)
            pdf = hub.download(ids[0], tmp / "document.pdf")
            cdr, metrics = parse_pdf(pdf, ids[0], device=device, resume=ctx.resume or None,
                                     checkpoint=ctx.save, progress=ctx.report)
            run_id = str(uuid.uuid4())
            out = {"canonical_document": cdr, "_components": components(cdr), "_metrics": metrics, "_run_id": run_id}
            tender_id = ctx.job.get("tender_id")
            if not tender_id:                # e.g. a company document (SF-01): parsed, but requirements need a tender
                return out
            ctx.report("requirements", 0.96)
            t0 = time.perf_counter()
            texts = check_texts(pdf, cdr)
            reqs, gem = [], []
            if gem_fields.is_gem_bid(cdr):
                gem = gem_fields.extract(cdr, texts, tender_id, run_id)
                reqs += gem
                out["_components"].append({"role": "extractor", "name": "gem_fields", "version": "0.1.0", "config_hash": None})
            with pdfplumber.open(pdf) as doc:
                region = region_reader(doc)
                found, stats = obligations.extract(cdr, texts, tender_id, run_id, region_text=region)
                chk, cstats = checklist.extract(cdr, texts, tender_id, run_id, region_text=region, gem_items=gem)
            reqs += found
            if corrigendum.is_corrigendum(cdr):           # P4-04, D-010: amendments to the other documents
                amends, astats = corrigendum.extract(cdr, texts, tender_id, run_id)
                mark_ocr_sources(amends, {ids[0]: ocr_page_numbers(cdr)})
                out["amendments"] = amends
                metrics["amendments"] = astats
                out["_components"].append({"role": "extractor", "name": "corrigendum", "version": corrigendum.VERSION, "config_hash": None})
            out["_components"] += [{"role": "extractor", "name": "obligations", "version": obligations.VERSION, "config_hash": None},
                                   {"role": "extractor", "name": "checklist", "version": checklist.VERSION, "config_hash": None}]
            mark_ocr_sources([reqs, chk], {ids[0]: ocr_page_numbers(cdr)})
            out["requirements"] = reqs
            out["checklist"] = chk
            metrics["requirements_s"] = round(time.perf_counter() - t0, 3)
            metrics["obligations"] = stats
            metrics["checklist"] = cstats
            return out
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return handle


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--device", default=os.environ.get("TIP_DEVICE", "auto"))
    ap.add_argument("--name", default=os.environ.get("TIP_WORKER_NAME", "gpu-worker"))
    a = ap.parse_args()
    workdir = Path(os.environ.get("TIP_WORKER_TMP", Path(tempfile.gettempdir()) / "tip-worker")) / a.name
    shutil.rmtree(workdir, ignore_errors=True)          # leftovers of a killed run
    workdir.mkdir(parents=True, exist_ok=True)
    hub = HttpHub(os.environ.get("TIP_HUB_URL", "http://127.0.0.1:8000"), os.environ["TIP_WORKER_TOKEN"], timeout=120)
    llm = OllamaAdapter(os.environ.get("TIP_MODEL", model_pass.MODEL), url=os.environ.get("TIP_OLLAMA_URL", "http://127.0.0.1:11434"))
    if os.environ.get("TIP_MODEL_THREADS"):     # cap the model's CPU threads so the laptop stays usable (slower pass)
        llm.DEFAULTS = {**OllamaAdapter.DEFAULTS, "num_thread": int(os.environ["TIP_MODEL_THREADS"])}
    cache = model_pass.AnswerCache(os.environ["TIP_ANSWER_CACHE"]) if os.environ.get("TIP_ANSWER_CACHE") else None   # D-007, opt-in
    ai = AIRouter(hub, llm)              # D-016: the provider chosen in the portal, else the local model
    w = Worker(hub, a.name, {"triage_document": make_triage_handler(hub, ai, workdir),
                             "parse_document": with_pack(make_parse_handler(hub, a.device, workdir)),
                             "extract_requirements": with_pack(make_extract_handler(hub, ai, workdir, cache)),
                             "reconcile_requirements": with_pack(make_reconcile_handler(hub, workdir)),
                             "map_compliance": with_pack(make_compliance_handler(hub, ai, workdir)),
                             "evaluate_pack": make_evaluate_handler(hub, workdir)}, heartbeat_s=15, hardware=hardware())
    while True:
        try:
            r = w.run_once()
        except httpx.TransportError as e:       # hub restarting or not up yet
            if not a.loop:
                raise
            print("hub unavailable, retrying:", type(e).__name__, flush=True)
            time.sleep(5)
            continue
        except httpx.HTTPStatusError as e:      # a server error on one call must not stop the worker; the hub requeues the job
            if not a.loop or e.response.status_code < 500:
                raise
            print("hub error, carrying on:", e.response.status_code, e.request.url.path, flush=True)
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
