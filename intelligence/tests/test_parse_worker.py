"""Real worker handler (P3-01): downloads through the hub, returns a contract-valid result, always cleans up."""
from pathlib import Path

import pytest

import worker.__main__ as wm
from docintel.adapters.base import ParserConfig
from pdfgen import lines, write_pdf
from test_pipeline import VID, LossyParser, cdr_errors
from worker.runtime import Context


class FakeHub:
    def __init__(self, src: Path):
        self.src, self.dests = src, []

    def download(self, version_id, dest: Path):
        self.dests.append(dest)
        dest.write_bytes(self.src.read_bytes())
        return dest


def ctx(job, saves):
    return Context(job, {}, lambda stage, p, message=None: None, saves.append)


@pytest.fixture
def lossy(monkeypatch):
    import docintel.pipeline as pl
    real = pl.parse_pdf
    monkeypatch.setattr(wm, "parse_pdf", lambda *a, **k: real(*a, **{**k, "parser": LossyParser(), "cfg": ParserConfig()}))


def test_handler_returns_valid_cdr_and_deletes_temp_files(tmp_path, lossy):
    hub = FakeHub(write_pdf(tmp_path / "src.pdf", [lines(1), []]))
    saves = []
    out = wm.make_parse_handler(hub, "cpu", workdir=tmp_path)(ctx({"input": {"document_version_ids": [VID]}}, saves))
    assert cdr_errors(out["canonical_document"]) == [] and out["canonical_document"]["document_version_id"] == VID
    assert out["_metrics"]["pages_no_text"] == 1 and saves and saves[-1]["next_page"] == 3
    assert [c["role"] for c in out["_components"]] == ["parser", "coverage_guard"]       # no tender: parse only
    assert not hub.dests[0].parent.exists()


def test_handler_cleans_up_on_failure(tmp_path, monkeypatch):
    hub = FakeHub(write_pdf(tmp_path / "src.pdf", [lines(1)]))

    def boom(*a, **k):
        raise RuntimeError("parser crashed")

    monkeypatch.setattr(wm, "parse_pdf", boom)
    with pytest.raises(RuntimeError):
        wm.make_parse_handler(hub, "cpu", workdir=tmp_path)(ctx({"input": {"document_version_ids": [VID]}}, []))
    assert not hub.dests[0].parent.exists()


def test_handler_refuses_multiple_versions(tmp_path):
    with pytest.raises(ValueError):
        wm.make_parse_handler(FakeHub(tmp_path), "cpu")(ctx({"input": {"document_version_ids": [VID, VID]}}, []))


def test_gem_bid_yields_metadata_items_with_the_run_id(tmp_path, lossy):
    page = ["Bid Number: GEM/2026/B/1234567 Dated: 01-11-2026", "EMD Amount 50000"] + lines(1, 10)
    hub = FakeHub(write_pdf(tmp_path / "gem.pdf", [page]))
    out = wm.make_parse_handler(hub, "cpu", workdir=tmp_path)(
        ctx({"input": {"document_version_ids": [VID]}, "tender_id": "22222222-2222-4222-8222-222222222222"}, []))
    items = {i["attribute"]: i for i in out["requirements"]}
    assert items["gem.bid_number"]["normalized"]["value"] == "GEM/2026/B/1234567"
    assert items["gem.emd_amount"]["normalized"]["value"] == 50000
    assert items["gem.emd_amount"]["sources"][0]["verification"] == "verbatim"
    assert items["gem.estimated_value"]["modality"] == "not_stated"
    assert {i["run_id"] for i in out["requirements"]} == {out["_run_id"]}
    assert "extractor" in [c["role"] for c in out["_components"]]
    from worker.hub_http import HttpHub
    body = HttpHub("http://x", "t").build_result("j", 1, "succeeded", out, None, {"worker_id": "w"})
    assert body["manifest"]["run_id"] == out["_run_id"]


def test_other_documents_yield_obligation_candidates_but_no_gem_fields(tmp_path, lossy):
    hub = FakeHub(write_pdf(tmp_path / "rfp.pdf", [lines(1)]))
    out = wm.make_parse_handler(hub, "cpu", workdir=tmp_path)(ctx({"input": {"document_version_ids": [VID]}, "tender_id": "t"}, []))
    attrs = {i["attribute"] for i in out["requirements"]}
    assert attrs and all(a.startswith("obligation.") for a in attrs)               # "the bidder shall submit ..." lines
    assert all(i["needs_review"] and i["sources"][0]["verification"] != "unverified" for i in out["requirements"])
    assert out["_metrics"]["obligations"]["items"] == len(out["requirements"])


def test_handler_recreates_a_vanished_work_folder(tmp_path, lossy):
    work = tmp_path / "work"                       # removed after start-up, as seen on 17 Nov 2026
    hub = FakeHub(write_pdf(tmp_path / "src.pdf", [lines(1)]))
    out = wm.make_parse_handler(hub, "cpu", workdir=work)(ctx({"input": {"document_version_ids": [VID]}, "tender_id": "t"}, []))
    assert out["canonical_document"]["document_version_id"] == VID and work.exists() and list(work.iterdir()) == []


def test_document_without_tender_is_parsed_but_yields_no_requirements(tmp_path, lossy):
    hub = FakeHub(write_pdf(tmp_path / "company.pdf", [lines(1)]))
    out = wm.make_parse_handler(hub, "cpu", workdir=tmp_path)(ctx({"input": {"document_version_ids": [VID]}, "tender_id": None}, []))
    assert out["canonical_document"]["document_version_id"] == VID and "requirements" not in out


def requirement_errors(item):
    import json
    from jsonschema import Draft202012Validator, FormatChecker
    from referencing import Registry, Resource
    from test_pipeline import SCHEMAS
    reg, target = Registry(), None
    for p in SCHEMAS.glob("*.json"):
        s = json.loads(p.read_text(encoding="utf-8"))
        reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        if p.name.startswith("extracted-requirement"):
            target = s
    return [e.message for e in Draft202012Validator(target, registry=reg, format_checker=FormatChecker()).iter_errors(item)]


class CanonicalHub(FakeHub):
    def __init__(self, src, cdr):
        super().__init__(src)
        self.cdr = cdr

    def canonical(self, version_id):
        return self.cdr


def test_extract_handler_merges_model_and_rules_and_resumes(tmp_path, lossy):
    """P4-01, D-005: stored parse in, merged contract-valid requirements out; a checkpoint per window."""
    from aiengine.llm import GenStats
    tid = "22222222-2222-4222-8222-222222222222"
    src = write_pdf(tmp_path / "src.pdf", [lines(1, 6)])
    cdr = wm.make_parse_handler(FakeHub(src), "cpu", workdir=tmp_path)(ctx({"input": {"document_version_ids": [VID]}}, []))["canonical_document"]
    first = next(b for b in cdr["blocks"] if "1.2" in b["text"])
    quote = "the bidder shall submit document number 102 before the deadline."

    class LLM:
        model, calls = "fake-model", 0

        def version(self):
            return "0"

        def generate_json(self, system, prompt, schema, options=None):
            LLM.calls += 1
            uid = next(l.split("]")[0][1:] for l in prompt.splitlines() if "102" in l)
            return {"requirements": [{"unit": uid, "quote": quote, "category": "submission", "modality": "mandatory",
                                      "disqualifying": True, "proof_required": []}]}, GenStats("fake", valid_json=True)

    saves = []
    hub = CanonicalHub(src, cdr)
    job = {"input": {"document_version_ids": [VID]}, "tender_id": tid}
    out = wm.make_extract_handler(hub, LLM(), workdir=tmp_path)(ctx(job, saves))
    reqs = out["requirements"]
    assert reqs and all(requirement_errors(r) == [] for r in reqs)
    hit = [r for r in reqs if quote in r["text"]]
    assert len(hit) == 1 and hit[0]["found_by"] == ["rules", "model"] and not hit[0]["disqualifying"]   # no rejection words
    assert all(r["found_by"] for r in reqs) and first
    m = out["_metrics"]["documents"][VID]["model"]
    assert m["windows"] == LLM.calls == len(saves[-1][VID]) and m["confirmed_rule_items"] == 1
    assert not hub.dests[0].parent.exists()
    # Restarted after the last window: nothing is asked again and the result is the same set.
    again = wm.make_extract_handler(CanonicalHub(src, cdr), LLM(), workdir=tmp_path)(Context(job, saves[-1], lambda s, p, m=None: None, lambda d: None))
    assert LLM.calls == m["windows"] and len(again["requirements"]) == len(reqs)


def test_reconcile_handler_reads_every_document_and_cleans_up(tmp_path, lossy, monkeypatch):
    """P4-02, D-006: the GeM bid's fields against the other documents; conflicts and checks out, no temp files left."""
    tid, other = "22222222-2222-4222-8222-222222222222", "44444444-4444-4444-8444-444444444444"
    src = write_pdf(tmp_path / "src.pdf", [lines(1, 4)])
    cdr = wm.make_parse_handler(FakeHub(src), "cpu", workdir=tmp_path)(ctx({"input": {"document_version_ids": [VID]}}, []))["canonical_document"]
    monkeypatch.setattr(wm.gem_fields, "is_gem_bid", lambda c: c is gem_cdr)
    monkeypatch.setattr(wm.gem_fields, "extract", lambda c, t, tender, run: [{"attribute": "gem.emd_amount"}])
    seen = {}

    def fake_reconcile(gem, others, tender):
        seen.update(gem=gem, others=[o[0] for o in others], tender=tender)
        return [{"conflict_id": "c"}], [{"attribute": "emd_amount"}]
    monkeypatch.setattr(wm.reconcile, "reconcile", fake_reconcile)
    gem_cdr = dict(cdr)

    class TwoDocs(FakeHub):
        def canonical(self, version_id):
            return gem_cdr if version_id == VID else cdr
    hub = TwoDocs(src)
    out = wm.make_reconcile_handler(hub, workdir=tmp_path)(ctx({"input": {"document_version_ids": [VID, other]}, "tender_id": tid}, []))
    assert out["conflicts"] == [{"conflict_id": "c"}] and out["_metrics"]["checks"] == [{"attribute": "emd_amount"}]
    assert seen == {"gem": [{"attribute": "gem.emd_amount"}], "others": [other], "tender": tid}
    assert out["_metrics"]["documents_compared"] == 1 and not hub.dests[0].parent.exists()
