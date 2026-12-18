"""E-02 OCR benchmark (T-106).

python experiments/e02_ocr.py --candidate rapidocr|docling-rapidocr [--out <run dir>]

Set A (automatic reference): born-digital pages are rendered to images and OCR'd; the PDF text layer is the
reference. Latin tokens only; Devanagari and CID glyphs are removed from the reference.
Key fields: the GeM metadata fallback is applied to the text layer (reference) and to OCR text (candidate).
Set B: GEM-SIDBI has no text layer, so no automatic reference exists. Its OCR fields are saved for human check.
Emails and phone numbers are redacted before raw text is saved.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DOCS, Sampler, run_dir, save  # noqa: E402

import pdfplumber  # noqa: E402

from aiengine.validate import gem_metadata  # noqa: E402

SET_A = [("GEM-BOB", list(range(1, 8))), ("RFP-BOB", [21, 27, 33, 76, 77, 78, 79, 80])]
SET_B = [("GEM-SIDBI", list(range(1, 8)))]
TOK = re.compile(r"[A-Za-z0-9]+")
NUMTOK = re.compile(r"\d[\d,./:-]*\d|\d")


def clean(t: str) -> str:
    t = re.sub(r"\(cid:\d+\)", " ", t)
    return re.sub(r"[ऀ-ॿ-�]+", " ", t)


def redact(t: str) -> str:
    t = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "<email>", t)
    return re.sub(r"(?<!\d)(\+?91[- ]?)?\d{10}(?!\d)", "<phone>", t)


def pr(ref: Counter, got: Counter):
    tp = sum((ref & got).values())
    return tp / max(sum(ref.values()), 1), tp / max(sum(got.values()), 1)


def engine(name):
    if name == "rapidocr":
        from docintel.ocr import RapidOcrEngine
        e = RapidOcrEngine()
        return lambda path, page: e.page_text(path, page)
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    opts = PdfPipelineOptions(do_ocr=True, do_table_structure=True, ocr_options=RapidOcrOptions(force_full_page_ocr=True))
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    return lambda path, page: conv.convert(str(path), page_range=(page, page)).document.export_to_text()


def run(name, out: Path):
    ocr = engine(name)
    rows, texts = [], {}
    for doc, pages in SET_A + SET_B:
        path = DOCS[doc]
        with pdfplumber.open(path) as d:
            layer = {n: clean(d.pages[n - 1].extract_text() or "") for n in pages}
        for n in pages:
            with Sampler() as s:
                txt = ocr(path, n)
            texts[f"{doc}:{n}"] = redact(txt)
            r = {"doc": doc, "page": n, "seconds": round(s.seconds, 2), "peak_rss_mb": round(s.peak_rss_mb)}
            ref = Counter(TOK.findall(layer[n].lower()))
            if sum(ref.values()) > 20:
                got = Counter(TOK.findall(clean(txt).lower()))
                r["token_recall"], r["token_precision"] = [round(x, 4) for x in pr(ref, got)]
                nref, ngot = Counter(NUMTOK.findall(layer[n])), Counter(NUMTOK.findall(txt))
                r["number_recall"] = round(pr(nref, ngot)[0], 4) if nref else None
            rows.append(r)
            print(json.dumps(r), flush=True)
    fields = {}
    for doc in ("GEM-BOB", "GEM-SIDBI"):
        ocr_all = " ".join(texts[f"{doc}:{n}"] for n in range(1, 8))
        fields[doc] = {"ocr": gem_metadata(clean(ocr_all))}
        if doc == "GEM-BOB":
            with pdfplumber.open(DOCS[doc]) as d:
                ref = gem_metadata(clean(" ".join(p.extract_text() or "" for p in d.pages)))
            fields[doc]["text_layer_reference"] = ref
            keys = [k for k, v in ref.items() if v != "not_stated"]
            fields[doc]["key_field_accuracy"] = round(sum(fields[doc]["ocr"][k] == ref[k] for k in keys) / len(keys), 4)
            fields[doc]["fields_compared"] = keys
    save(out / f"pages_{name}.json", rows)
    save(out / f"ocr_text_{name}.json", texts)
    save(out / f"fields_{name}.json", fields)
    print(json.dumps(fields, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True, choices=["rapidocr", "docling-rapidocr"])
    ap.add_argument("--out")
    a = ap.parse_args()
    out = Path(a.out) if a.out else run_dir("E-02", {"set_a": SET_A, "set_b": SET_B, "dpi": 200, "candidate": a.candidate})
    run(a.candidate, out)
    print(out)
