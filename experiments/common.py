"""Shared experiment plumbing: environment capture, resource sampling, raw result storage.

Every run writes experiments/results/<E-id>/<UTC timestamp>/ with env.json, config.json and raw outputs.
Raw results are never edited after the run.
"""
import json
import os
import platform
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "intelligence"), str(ROOT / "eval")]
SOURCES = Path(os.environ.get("TIP_SOURCES", ROOT.parent / "Material Given By Manager-20261102T134317Z-1-001" / "Material Given By Manager"))
DOCS = {
    "GEM-BOB": SOURCES / "GeM-Bidding-9532432-29-25.pdf",
    "GEM-SIDBI": SOURCES / "Gem Bidding_10092026.pdf",
    "RFP-BOB": SOURCES / "RFP-DPDP-29-25.pdf",
    "PREBID-BOB": SOURCES / "Prebid-clarifications-28-10.pdf",
}
PACKAGES = ["docling", "docling-core", "docling-ibm-models", "pdfplumber", "pypdfium2", "rapidocr", "onnxruntime",
            "torch", "transformers", "sentence-transformers", "rank-bm25", "requests"]


def _nvml():
    try:
        import pynvml
        pynvml.nvmlInit()
        return pynvml, pynvml.nvmlDeviceGetHandleByIndex(0)
    except Exception:
        return None, None


def environment() -> dict:
    pv = {}
    for p in PACKAGES:
        try:
            pv[p] = version(p)
        except PackageNotFoundError:
            pv[p] = None
    nv, h = _nvml()
    gpu = None
    if nv:
        try:
            gpu = {"name": nv.nvmlDeviceGetName(h), "vram_mb": nv.nvmlDeviceGetMemoryInfo(h).total // 2**20,
                   "driver": nv.nvmlSystemGetDriverVersion()}
        except Exception as e:
            gpu = {"error": f"NVML: {e}"}
    try:
        import torch
        cuda = {"available": torch.cuda.is_available(), "torch_cuda": torch.version.cuda}
    except Exception:
        cuda = None
    try:
        ollama = subprocess.run(["ollama", "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        ollama = None
    return {"captured_at": datetime.now(timezone.utc).isoformat(), "host": platform.node(), "os": platform.platform(),
            "python": sys.version.split()[0], "cpu": platform.processor(), "cpu_threads": psutil.cpu_count(),
            "ram_gb": round(psutil.virtual_memory().total / 2**30, 1), "gpu": gpu, "cuda": cuda, "ollama": ollama,
            "packages": pv}


class Sampler:
    """Samples peak RSS of this process tree, peak GPU memory used, max GPU temperature and GPU utilisation."""

    def __init__(self, interval: float = 0.25, pids: list[int] | None = None):
        self.interval, self.extra = interval, pids or []
        self.peak_rss_mb = self.peak_vram_mb = self.max_temp_c = 0
        self.base_vram_mb = 0
        self.nvml_errors = 0
        self.util = []
        self._stop = threading.Event()

    def _rss(self):
        procs = [psutil.Process()] + psutil.Process().children(recursive=True)
        for pid in self.extra:
            try:
                procs.append(psutil.Process(pid))
            except psutil.Error:
                pass
        total = 0
        for p in procs:
            try:
                total += p.memory_info().rss
            except psutil.Error:
                pass
        return total / 2**20

    def _run(self):
        nv, h = _nvml()
        while not self._stop.is_set():
            self.peak_rss_mb = max(self.peak_rss_mb, self._rss())
            if nv:
                # NVML on this laptop intermittently returns "Unknown Error"; skip that sample and count it.
                try:
                    used = nv.nvmlDeviceGetMemoryInfo(h).used / 2**20
                    self.peak_vram_mb = max(self.peak_vram_mb, used)
                    self.max_temp_c = max(self.max_temp_c, nv.nvmlDeviceGetTemperature(h, 0))
                    self.util.append(nv.nvmlDeviceGetUtilizationRates(h).gpu)
                except Exception:
                    self.nvml_errors += 1
            self._stop.wait(self.interval)

    def __enter__(self):
        nv, h = _nvml()
        if nv:
            try:
                self.base_vram_mb = nv.nvmlDeviceGetMemoryInfo(h).used / 2**20
            except Exception:
                self.nvml_errors += 1
        self._t0 = time.time()
        self._th = threading.Thread(target=self._run, daemon=True)
        self._th.start()
        return self

    def __exit__(self, *a):
        self.seconds = time.time() - self._t0
        self._stop.set()
        self._th.join()

    def summary(self) -> dict:
        return {"seconds": round(self.seconds, 2), "peak_rss_mb": round(self.peak_rss_mb), "vram_before_mb": round(self.base_vram_mb),
                "peak_vram_used_mb": round(self.peak_vram_mb), "max_gpu_temp_c": self.max_temp_c,
                "mean_gpu_util_pct": round(sum(self.util) / len(self.util), 1) if self.util else None,
                "gpu_samples": len(self.util), "nvml_errors": self.nvml_errors}


def run_dir(eid: str, config: dict) -> Path:
    d = ROOT / "experiments" / "results" / eid / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    d.mkdir(parents=True)
    save(d / "env.json", environment())
    save(d / "config.json", config)
    return d


def save(path: Path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
