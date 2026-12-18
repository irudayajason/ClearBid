"""Parse pipeline (P3-01): coverage guard, no-text reporting, checkpoint resume, contract validity.

A fake primary parser (pdfplumber that loses chosen pages) stands in for Docling, so these tests are fast and do not
need a GPU. The real Docling path is exercised by the integration run recorded in experiments/reports/B-01.md.
"""
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from docintel.adapters.base import ParserConfig
from docintel.adapters.pdfplumber_adapter import PdfplumberAdapter
from docintel.pipeline import _pack, _unpack, parse_pdf
from pdfgen import lines, write_pdf

VID = "33333333-3333-4333-8333-333333333333"
SCHEMAS = Path(__file__).resolve().parents[2] / "contracts" / "schemas"


class LossyParser:
    """pdfplumber, but text on `drop` pages vanishes, as Docling did on RFP p. 80."""
    name = "lossy"

    def __init__(self, drop=()):
        self.inner, self.drop, self.calls = PdfplumberAdapter(), set(drop), []

    def parse(self, path, pages, cfg):
        self.calls.append(pages)
        raw = self.inner.parse(path, pages, cfg)
        raw.parser = self.name
        raw.blocks = [b for b in raw.blocks if b.page not in self.drop]
        return raw


def cdr_errors(cdr):
    reg, target = Registry(), None
    for p in SCHEMAS.glob("*.json"):
        s = json.loads(p.read_text(encoding="utf-8"))
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        if p.name.startswith("canonical-document"):
            target = s
    return [e.message for e in Draft202012Validator(target, registry=reg, format_checker=FormatChecker()).iter_errors(cdr)]


def page(cdr, n):
    return next(p for p in cdr["pages"] if p["page"] == n)


@pytest.fixture
def pdf(tmp_path):
    # page 3 has no text layer (the GEM-SIDBI case)
    return write_pdf(tmp_path / "t.pdf", [lines(1), lines(2), [], lines(4)])


def test_guard_restores_dropped_page_and_flags_it(pdf):
    cdr, m = parse_pdf(pdf, VID, parser=LossyParser(drop={2}), cfg=ParserConfig(), range_size=2)
    assert cdr_errors(cdr) == []
    assert "coverage_fallback" in page(cdr, 2)["quality"]["flags"] and page(cdr, 2)["quality"]["score"] <= 0.8
    text2 = " ".join(b["text"] for b in cdr["blocks"] if b["page"] == 2)
    assert "document number 201" in text2
    assert m["pages_coverage_fallback"] == 1 and m["guard"]["2"]["before"] == 0.0 and m["guard"]["2"]["after"] >= 0.8
    assert "coverage_fallback" not in page(cdr, 1)["quality"]["flags"]


def test_no_text_page_is_reported_never_silently_empty(pdf):
    cdr, m = parse_pdf(pdf, VID, parser=LossyParser(), cfg=ParserConfig())
    p3 = page(cdr, 3)
    assert p3["text_source"] == "none" and "no_text_layer" in p3["quality"]["flags"] and p3["quality"]["score"] == 0.0
    assert cdr["coverage"] == {"pages_total": 4, "pages_ok": 3, "failed_pages": [3]}
    assert m["pages_no_text"] == 1 and m["pages_failed"] == 1
    assert [p["page"] for p in cdr["pages"]] == [1, 2, 3, 4]


def test_all_no_text_document_skips_parser(tmp_path):
    pdf = write_pdf(tmp_path / "scan.pdf", [[], []])
    parser = LossyParser()
    cdr, _ = parse_pdf(pdf, VID, parser=parser, cfg=ParserConfig())
    assert parser.calls == [] and cdr["coverage"]["failed_pages"] == [1, 2] and cdr_errors(cdr) == []


def test_checkpoint_resume_redoes_at_most_one_range(pdf):
    full, _ = parse_pdf(pdf, VID, parser=LossyParser(), cfg=ParserConfig(), range_size=1)
    saved = []

    def kill_after_two(cp):
        saved.append(cp)
        if len(saved) == 2:
            raise KeyboardInterrupt("worker killed")

    with pytest.raises(KeyboardInterrupt):
        parse_pdf(pdf, VID, parser=LossyParser(), cfg=ParserConfig(), range_size=1, checkpoint=kill_after_two)
    assert saved[-1]["next_page"] == 3
    resumed_parser = LossyParser()
    cdr, m = parse_pdf(pdf, VID, parser=resumed_parser, cfg=ParserConfig(), range_size=1, resume=saved[-1])
    assert resumed_parser.calls == [(4, 4)]                 # page 3 has no text; pages 1-2 came from the checkpoint
    assert m["resumed_from_page"] == 3
    strip = lambda c: [(b["page"], b["text"]) for b in c["blocks"]]
    assert strip(cdr) == strip(full) and cdr["coverage"] == full["coverage"]


def test_checkpoint_fits_hub_limit_and_round_trips(pdf):
    raw = PdfplumberAdapter().parse(pdf, None, ParserConfig())
    blob = _pack([raw])
    assert len(blob) < 1_000_000
    back = _unpack(blob)[0]
    assert [(b.page, b.text, b.bbox) for b in back.blocks] == [(b.page, b.text, b.bbox) for b in raw.blocks]


def test_timings_recorded(pdf):
    _, m = parse_pdf(pdf, VID, parser=LossyParser(), cfg=ParserConfig())
    for k in ("triage_s", "text_layer_s", "parse_s", "guard_s", "normalise_s", "total_s", "seconds_per_page"):
        assert m[k] >= 0
