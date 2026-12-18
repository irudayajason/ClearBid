"""P4-04 follow-ups (D-010): text layer read once (KI-11), Docling adapter kept (KI-12), number words (KI-32),
model windows with nothing to find are skipped (KI-28)."""
from aiengine.extract import run_windows, worth_asking
from aiengine.validate import check_numbers, numbers_in
from aiengine.windows import Unit
from docintel import pipeline
from pdfgen import lines, write_pdf


def test_number_words_count_but_never_change_a_value():
    assert {3, 25} <= numbers_in("at least three years and twenty-five engineers")
    assert check_numbers([3], "minimum three (3) years") and check_numbers([3], "three years of experience")
    assert not check_numbers([5], "three years") and not check_numbers([200], "engine of 2000 CC")
    assert 1 not in numbers_in("someone, anyone")                    # whole words only


def test_text_layer_is_read_once_per_file(tmp_path, monkeypatch):
    pdf = write_pdf(tmp_path / "a.pdf", [lines(1), lines(2)])
    calls = []
    real = pipeline.pdfplumber.open

    def counting(path, *a, **k):
        calls.append(path)
        return real(path, *a, **k)
    monkeypatch.setattr(pipeline.pdfplumber, "open", counting)
    first = pipeline.page_texts(pdf)
    assert pipeline.page_texts(pdf) == first and len(calls) == 1
    write_pdf(pdf, [lines(3)])                                       # a changed file is read again
    assert "300" not in first[1] and "301" in pipeline.page_texts(pdf)[1] and len(calls) == 2


def test_docling_adapter_is_reused(monkeypatch):
    monkeypatch.setattr(pipeline, "_ADAPTER", None)
    a, _ = pipeline.default_parser("cpu")
    b, _ = pipeline.default_parser("cpu")
    assert a is b


def unit(text, table=None):
    return Unit(uid="u1", page=1, top=0, text=text, section_path=[], bbox=None, table_id=table)


class Boom:
    model = "m"

    def generate(self, *a, **k):
        raise AssertionError("the model must not be asked")


def test_contents_and_cover_windows_are_not_sent_to_the_model():
    toc = [unit("1. Introduction ........ 4"), unit("2. Scope of work ........ 9"), unit("Bank of Baroda")]
    assert not worth_asking(toc)
    assert worth_asking([unit("Real-time integration health dashboard with alerts for failures.")])   # list item, no obligation word
    assert worth_asking([unit("Yes", table="t-1")]) and worth_asking([unit("Bidder shall comply")])
    done = run_windows(Boom(), [toc])
    assert done["0"]["items"] == [] and done["0"]["stats"]["skipped"] == "no_obligation_words"
