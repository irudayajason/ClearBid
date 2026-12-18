"""P7 (decision D-014): the worker's evaluate_pack handler runs the rule extractor on each case's stored document with
the candidate pack's settings and reports the gate; the worker's own settings are untouched afterwards."""
import worker.__main__ as wm
from aiengine import pack
from pdfgen import write_pdf
from test_context_checklist import VID
from test_packs import ROWS, fixture
from test_parse_worker import CanonicalHub
from worker.runtime import Context

CASE = {"case_id": "c1", "document_version_id": VID, "page": 4, "quote": "Cookie banner manager", "expected": {"present": True}}


def run(tmp_path, settings):
    d, _ = fixture()
    pdf = write_pdf(tmp_path / f"src-{settings['table_row_min_words']}.pdf", [[], [], [], [" ".join(r) for r in ROWS]])
    job = {"job_id": "j", "job_type": "evaluate_pack", "tender_id": None,
           "input": {"document_version_ids": [VID], "options": {"pack": settings, "pack_id": "p", "cases": [CASE]}}}
    out = wm.make_evaluate_handler(CanonicalHub(pdf, d), workdir=tmp_path / "work")(Context(job, {}, lambda s, p, m=None: None, lambda x: None))
    return out["_metrics"]["gate"]


def test_gate_by_pack_and_settings_restored(tmp_path):
    good = run(tmp_path, {"table_row_min_words": 3})
    assert (good["passed"], good["failed"], good["case_ids"], good["pack_id"]) == (1, 0, ["c1"], "p")
    bad = run(tmp_path, {"table_row_min_words": 8})
    assert bad["failed"] == 1 and bad["cases"][0]["found"] is False
    assert pack.get("table_row_min_words") == 8 and not list((tmp_path / "work").glob("tip-job-*"))    # defaults back, temp files gone
