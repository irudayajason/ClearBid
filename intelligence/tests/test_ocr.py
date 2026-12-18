"""D-009 (dormant; TIP_OCR=1 switches it on): pages with no text layer are read with OCR; quotes on them are at most ocr_fuzzy; GeM fields survive OCR text.

A fake parser stands in for Docling + RapidOCR so these tests are fast. The real path was run on a "Print to PDF"
GeM bid (8 pages, no text layer) on 29 Nov 2026; see docs/decisions/D-009-ocr-for-pages-without-text.md.
"""
from docintel import gem_fields
from docintel.adapters.base import ParserConfig, RawBlock
from docintel.pipeline import check_texts, mark_ocr_sources, ocr_page_numbers, page_runs, parse_pdf
from pdfgen import lines, write_pdf
from test_gem_fields import cdr as gem_cdr
from test_pipeline import LossyParser, cdr_errors, page

VID = "33333333-3333-4333-8333-333333333333"


class OcrParser(LossyParser):
    """pdfplumber for text pages; with cfg.ocr, one recognised line per requested page (none on `blank` pages)."""
    supports_ocr = True

    def __init__(self, blank=()):
        super().__init__()
        self.blank, self.ocr_calls = set(blank), []

    def parse(self, path, pages, cfg):
        if not cfg.ocr:
            return super().parse(path, pages, cfg)
        self.ocr_calls.append(pages)
        raw = self.inner.parse(path, pages, ParserConfig())
        raw.blocks = [RawBlock(n, "paragraph", f"The bidder shall submit the scanned form {n}.", (40, 100, 400, 120))
                      for n in range(pages[0], pages[1] + 1) if n not in self.blank]
        return raw


def test_page_runs():
    assert page_runs([7, 1, 2, 3], 25) == [(1, 3), (7, 7)]
    assert page_runs(list(range(1, 6)), 2) == [(1, 2), (3, 4), (5, 5)]


def test_no_text_pages_are_read_by_ocr(tmp_path, monkeypatch):
    monkeypatch.setenv("TIP_OCR", "1")
    pdf = write_pdf(tmp_path / "t.pdf", [lines(1), [], [], lines(4)])
    parser = OcrParser()
    cdr, m = parse_pdf(pdf, VID, parser=parser, cfg=ParserConfig())
    assert cdr_errors(cdr) == []
    assert parser.ocr_calls == [(2, 3)]
    for n in (2, 3):
        p = page(cdr, n)
        assert p["text_source"] == "ocr" and "no_text_layer" not in p["quality"]["flags"] and p["quality"]["score"] == 0.7
    assert cdr["coverage"]["failed_pages"] == [] and m["pages_ocr"] == 2 and m["ocr_s"] >= 0
    assert ocr_page_numbers(cdr) == {2, 3}
    texts = check_texts(pdf, cdr)
    assert "scanned form 2" in texts[2] and "document number 101" in texts[1]


def test_page_ocr_cannot_read_stays_unread(tmp_path, monkeypatch):
    monkeypatch.setenv("TIP_OCR", "1")
    pdf = write_pdf(tmp_path / "t.pdf", [lines(1), [], []])
    cdr, m = parse_pdf(pdf, VID, parser=OcrParser(blank={3}), cfg=ParserConfig())
    assert page(cdr, 2)["text_source"] == "ocr"
    assert page(cdr, 3)["text_source"] == "none" and "no_text_layer" in page(cdr, 3)["quality"]["flags"]
    assert cdr["coverage"]["failed_pages"] == [3] and m["pages_ocr"] == 1


def test_ocr_is_off_unless_switched_on(tmp_path, monkeypatch):
    monkeypatch.delenv("TIP_OCR", raising=False)
    pdf = write_pdf(tmp_path / "t.pdf", [lines(1), []])
    parser = OcrParser()
    cdr, _ = parse_pdf(pdf, VID, parser=parser, cfg=ParserConfig())
    assert parser.ocr_calls == [] and cdr["coverage"]["failed_pages"] == [2]


def test_quotes_on_ocr_pages_are_at_most_ocr_fuzzy():
    items = [{"sources": [{"document_version_id": VID, "page": 2, "verification": "verbatim"},
                          {"document_version_id": VID, "page": 1, "verification": "verbatim"},
                          {"document_version_id": VID, "page": 2, "verification": "unverified"}]}]
    mark_ocr_sources(items, {VID: {2}})
    assert [s["verification"] for s in items[0]["sources"]] == ["ocr_fuzzy", "verbatim", "unverified"]


def test_gem_fields_from_ocr_text():
    """OCR puts the English label first, junk from the Hindi after it, and junk between label and value."""
    c = gem_cdr([("Bid End Date/Time//", "04-03-2024 15:00:00"),
                 ("Minimum Average Annual Turnover of the bidder (For 3 Years)/ 3 a (3 )", "200 Lakh (s)")],
                blocks=["Bid Number/a i ( ): GEM/2024/B/4607850 Dated/Gi：12-02-2024", "GeM"])
    c["pages"][0]["text_source"] = "ocr"
    assert gem_fields.is_gem_bid(c)
    text = {1: "\n".join([b["text"] for b in c["blocks"]] + [x["text"] for t in c["tables"] for x in t["cells"]])}
    got = {i["attribute"]: i for i in gem_fields.extract(c, text, "t")}
    assert got["gem.bid_number"]["text"] == "Bid number: GEM/2024/B/4607850"
    assert got["gem.dated"]["normalized"]["value"] == "2024-02-12"
    assert got["gem.bid_end"]["text"].endswith("04-03-2024 15:00:00")
    assert got["gem.min_avg_turnover"]["sources"]
    missing = got["gem.mse_relaxation"]
    assert missing["modality"] == "not_stated" and "read by OCR" in missing["text"] and missing["needs_review"]
