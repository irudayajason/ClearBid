"""Parse pipeline for text-based PDFs (P3-01; ADR-006; Document 05 A2-A3).

triage -> primary parser (Docling) in page ranges -> per-page coverage guard -> CDR.

- Coverage guard (E-01): Docling can silently drop body text it classes as a picture. Each page's words are compared
  with the PDF text layer (lines repeated on many pages removed). Below GUARD_RECALL the page's text blocks are
  replaced by pdfplumber blocks, the primary parser's tables are kept, and the page is flagged `coverage_fallback`.
- Pages with no text layer (scans, or "Print to PDF" files whose letters became shapes) get text_source "none", flag
  `no_text_layer`, and are listed in coverage.failed_pages, so they can never look complete.
- OCR is built but dormant (D-009, paused 29 Nov 2026 at the stakeholder's word): TIP_OCR=1 reads those pages with
  Docling + RapidOCR, full page (text_source "ocr", lower page score). Off by default because it costs ~30 s a page.
- Progress is checkpointed after every page range so a killed worker resumes (FR-39).
"""
import base64
import dataclasses
import os
import gzip
import json
import re
import time
from collections import Counter
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from typing import Callable

import pdfplumber

from .adapters.base import ParserConfig, RawBlock, RawCell, RawPage, RawParse, RawTable
from .adapters.pdfplumber_adapter import PdfplumberAdapter
from .cdr import normalize
from .triage import MIN_CHARS, triage

RANGE_SIZE = 25
OCR_PAGE_SCORE = 0.7    # D-009: recognised text can be wrong, so OCR pages count as lower quality
GUARD_RECALL = 0.8
GUARD_MIN_WORDS = 20      # pages with fewer body words are not judged
BOILERPLATE_PAGES = 20    # a line on more than this many pages is a header or footer
TOKEN = re.compile(r"[A-Za-z0-9]+")


_TEXTS: dict[tuple, dict[int, str]] = {}      # KI-11: the text layer of the last file read, reused within a job


def page_texts(path: Path) -> dict[int, str]:
    """The PDF text layer per page. Cached for the last file (by path, size and modification time), because triage,
    the coverage guard and the quote checks all need it and extracting it costs about as much as Docling (KI-11)."""
    st = os.stat(path)
    key = (str(Path(path).resolve()), st.st_size, st.st_mtime_ns)
    if key not in _TEXTS:
        with pdfplumber.open(path) as d:
            texts = {i: p.extract_text() or "" for i, p in enumerate(d.pages, 1)}
        _TEXTS.clear()
        _TEXTS[key] = texts
    return dict(_TEXTS[key])


def body_tokens(texts: dict[int, str]) -> dict[int, Counter]:
    freq = Counter(l.strip() for t in texts.values() for l in set(t.splitlines()) if l.strip())
    limit = BOILERPLATE_PAGES if len(texts) > BOILERPLATE_PAGES else len(texts) + 1
    boiler = {l for l, c in freq.items() if c > limit}
    return {n: Counter(TOKEN.findall(" ".join(l for l in t.splitlines() if l.strip() not in boiler).lower()))
            for n, t in texts.items()}


def parsed_tokens(raw: RawParse) -> dict[int, Counter]:
    per: dict[int, Counter] = {}
    for b in raw.blocks:
        per.setdefault(b.page, Counter()).update(TOKEN.findall(b.text.lower()))
    for t in raw.tables:
        for c in t.cells:
            per.setdefault(t.page, Counter()).update(TOKEN.findall(c.text.lower()))
    return per


def page_recall(ref: Counter, got: Counter) -> float | None:
    total = sum(ref.values())
    if total < GUARD_MIN_WORDS:
        return None
    return sum((ref & got).values()) / total


def apply_coverage_guard(raw: RawParse, path: Path, ref: dict[int, Counter], pages: list[int]) -> dict[int, dict]:
    """Replace text blocks of under-covered pages with pdfplumber blocks. Returns per-page guard results."""
    got = parsed_tokens(raw)
    weak = [n for n in pages if (r := page_recall(ref.get(n, Counter()), got.get(n, Counter()))) is not None and r < GUARD_RECALL]
    results = {}
    if not weak:
        return results
    with pdfplumber.open(path) as d:
        for n in weak:
            before = page_recall(ref[n], got.get(n, Counter()))
            boxes = [t.bbox for t in raw.tables if t.page == n and t.bbox]
            raw.blocks = [b for b in raw.blocks if b.page != n] + PdfplumberAdapter._blocks(d.pages[n - 1], n, boxes)
            after = page_recall(ref[n], parsed_tokens(raw).get(n, Counter()))
            results[n] = {"before": round(before, 3), "after": round(after, 3) if after is not None else None}
    raw.blocks.sort(key=lambda b: b.page)    # stable: keeps reading order within a page
    return results


def _pack(parts: list[RawParse]) -> str:
    return base64.b64encode(gzip.compress(json.dumps([asdict(p) for p in parts]).encode())).decode()


def _unpack(blob: str) -> list[RawParse]:
    out = []
    for d in json.loads(gzip.decompress(base64.b64decode(blob))):
        out.append(RawParse(d["parser"], d["version"], d["config"],
                            [RawPage(**p) for p in d["pages"]],
                            [RawBlock(**{**b, "bbox": tuple(b["bbox"]) if b["bbox"] else None}) for b in d["blocks"]],
                            [RawTable(t["page"], t["n_rows"], t["n_cols"],
                                      [RawCell(**{**c, "bbox": tuple(c["bbox"]) if c["bbox"] else None}) for c in t["cells"]],
                                      tuple(t["bbox"]) if t["bbox"] else None) for t in d["tables"]],
                            d["failed_pages"]))
    return out


def _merge(parts: list[RawParse], parser: str, ver: str, config: dict) -> RawParse:
    m = RawParse(parser, ver, config)
    for p in parts:
        m.pages += p.pages
        m.blocks += p.blocks
        m.tables += p.tables
        m.failed_pages += p.failed_pages
    m.pages.sort(key=lambda p: p.page)
    return m


def ocr_enabled() -> bool:
    return os.environ.get("TIP_OCR", "0") == "1"      # D-009: dormant unless switched on


def page_runs(pages: list[int], size: int) -> list[tuple[int, int]]:
    """Contiguous runs of page numbers, each at most `size` long: [1,2,3,7] -> [(1,3),(7,7)]."""
    runs: list[list[int]] = []
    for n in sorted(pages):
        if runs and n == runs[-1][1] + 1 and n - runs[-1][0] < size:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return [(a, b) for a, b in runs]


def ocr_page_numbers(cdr: dict) -> set[int]:
    return {p["page"] for p in cdr["pages"] if p.get("text_source") == "ocr"}


def check_texts(path: Path, cdr: dict) -> dict[int, str]:
    """The text quotes are checked against: the PDF text layer, or for OCR pages the recognised text (D-009)."""
    texts = page_texts(path)
    for n in ocr_page_numbers(cdr):
        parts = [b["text"] for b in cdr["blocks"] if b["page"] == n]
        parts += [c["text"] for t in cdr["tables"] for c in t["cells"] if (c.get("page") or t["pages"][0]) == n]
        texts[n] = "\n".join(parts)
    return texts


def mark_ocr_sources(obj, ocr: dict[str, set[int]]):
    """A quote on an OCR page matched recognised text, not a text layer, so it is at most `ocr_fuzzy` (D-009)."""
    if isinstance(obj, dict):
        if obj.get("verification") in ("verbatim", "normalized") and obj.get("page") in ocr.get(obj.get("document_version_id"), ()):
            obj["verification"] = "ocr_fuzzy"
        for v in obj.values():
            mark_ocr_sources(v, ocr)
    elif isinstance(obj, list):
        for v in obj:
            mark_ocr_sources(v, ocr)
    return obj


_ADAPTER = None     # KI-12: one Docling adapter per worker process, so its models load once, not for every job


def default_parser(device: str):
    global _ADAPTER
    from .adapters.docling_adapter import DoclingAdapter
    if device == "auto":
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"
    if _ADAPTER is None:
        _ADAPTER = DoclingAdapter()
    return _ADAPTER, ParserConfig(device=device)


def parse_pdf(path: Path, document_version_id: str, *, parser=None, cfg: ParserConfig | None = None, device: str = "auto",
              range_size: int = RANGE_SIZE, resume: dict | None = None,
              checkpoint: Callable[[dict], None] | None = None,
              progress: Callable[[str, float], None] | None = None) -> tuple[dict, dict]:
    """Returns (canonical-document payload, metrics). `resume` is a checkpoint previously passed to `checkpoint`."""
    if parser is None:
        parser, cfg = default_parser(device)
    cfg = cfg or ParserConfig()
    report = progress or (lambda stage, p: None)
    t = {}
    t0 = time.perf_counter()
    texts = page_texts(path)
    tri = triage(path, texts)
    t["triage_s"] = time.perf_counter() - t0
    n_pages = len(tri)
    no_text = [p.page for p in tri if p.chars < MIN_CHARS]
    text_pages = [p.page for p in tri if p.chars >= MIN_CHARS]

    t0 = time.perf_counter()
    ref = body_tokens(texts)
    t["text_layer_s"] = time.perf_counter() - t0

    ranges = [(a, min(a + range_size - 1, n_pages)) for a in range(1, n_pages + 1, range_size)]
    parts: list[RawParse] = _unpack(resume["partial"]) if resume and resume.get("partial") else []
    start = resume.get("next_page", 1) if resume else 1
    resumed_from = start if start > 1 else None
    t["parse_s"] = 0.0
    for a, b in ranges:
        if b < start:
            continue
        if not any(a <= n <= b for n in text_pages):      # nothing to parse in this range
            parts.append(RawParse(parser.name, "", {}, [RawPage(n, tri[n - 1].width, tri[n - 1].height, tri[n - 1].rotation)
                                                         for n in range(a, b + 1)]))
        else:
            t0 = time.perf_counter()
            parts.append(parser.parse(path, (a, b), cfg))
            t["parse_s"] += time.perf_counter() - t0
        report("parse", b / n_pages * 0.9)
        if checkpoint:
            checkpoint({"next_page": b + 1, "partial": _pack(parts)})

    ocr_on = bool(no_text) and ocr_enabled() and getattr(parser, "supports_ocr", False)
    ocr_pages: set[int] = set()
    t["ocr_s"] = 0.0
    if ocr_on:
        ocr_cfg = dataclasses.replace(cfg, ocr=True)
        runs = page_runs(no_text, range_size)
        for i, (a, b) in enumerate(runs):
            report("ocr", 0.9 * (i / len(runs)))
            t0 = time.perf_counter()
            part = parser.parse(path, (a, b), ocr_cfg)
            t["ocr_s"] += time.perf_counter() - t0
            part.pages = []                                # the pages are already listed; keep one entry each
            part.blocks = [x for x in part.blocks if x.page in range(a, b + 1)]
            part.tables = [x for x in part.tables if x.page in range(a, b + 1)]
            part.failed_pages = [n for n in part.failed_pages if a <= n <= b]
            parts.append(part)
            ocr_pages |= {x.page for x in part.blocks if x.text.strip()} | {x.page for x in part.tables}

    ver = next((p.version for p in parts if p.version), version("pdfplumber"))
    config = {"parser": parser.name, "device": cfg.device, "range_size": range_size, "guard_recall": GUARD_RECALL,
              "guard_min_words": GUARD_MIN_WORDS, "ocr": "rapidocr, full page, pages with no text layer (D-009)" if ocr_on else "off"}
    raw = _merge(parts, parser.name, ver, config)
    present = {p.page for p in raw.pages}
    for p in tri:                                          # a range that failed whole still lists its pages
        if p.page not in present:
            raw.pages.append(RawPage(p.page, p.width, p.height, p.rotation))
            if p.page in text_pages and p.page not in raw.failed_pages:
                raw.failed_pages.append(p.page)
    raw.pages.sort(key=lambda p: p.page)

    t0 = time.perf_counter()
    guard = apply_coverage_guard(raw, path, ref, [n for n in text_pages if n not in raw.failed_pages])
    t["guard_s"] = time.perf_counter() - t0
    report("normalise", 0.95)

    for p in tri:
        if p.page in ocr_pages:
            p.text_source, p.score = "ocr", OCR_PAGE_SCORE
            if "no_text_layer" in p.flags:
                p.flags.remove("no_text_layer")
        elif p.page in no_text:
            p.text_source, p.score = "none", 0.0
            if "no_text_layer" not in p.flags:
                p.flags.append("no_text_layer")
        elif p.text_source == "ocr":                       # some text but image-dominated: native text kept, flagged
            p.text_source = "native"
        if p.page in guard:
            p.flags.append("coverage_fallback")
            p.score = min(p.score, 0.8)
    raw.failed_pages = sorted((set(raw.failed_pages) - ocr_pages) | (set(no_text) - ocr_pages))

    t0 = time.perf_counter()
    cdr = normalize(raw, path, tri, document_version_id)
    t["normalise_s"] = time.perf_counter() - t0
    t["total_s"] = sum(v for k, v in t.items())
    metrics = {**{k: round(v, 3) for k, v in t.items()}, "pages": n_pages, "pages_no_text": len(no_text), "pages_ocr": len(ocr_pages),
               "pages_coverage_fallback": len(guard), "guard": {str(k): v for k, v in guard.items()},
               "pages_failed": len(cdr["coverage"]["failed_pages"]), "device": cfg.device, "resumed_from_page": resumed_from,
               "seconds_per_page": round(t["total_s"] / max(n_pages, 1), 3)}
    return cdr, metrics
