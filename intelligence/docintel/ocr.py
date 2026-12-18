"""OCR for pages triage routes to OCR (T-106, ADR-007). Pages are rendered with pypdfium2.

Each OCR line becomes a block with a bbox in PDF points (top-left origin) and the engine's confidence.
"""
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium

from .adapters.base import RawBlock

DPI = 200


def render(path: Path, page: int, dpi: int = DPI):
    pdf = pdfium.PdfDocument(str(path))
    try:
        return pdf[page - 1].render(scale=dpi / 72).to_pil()
    finally:
        pdf.close()


class RapidOcrEngine:
    name = "rapidocr"

    def __init__(self, use_cuda: bool = False):
        from rapidocr import RapidOCR
        self.version = version("rapidocr")
        params = {"EngineConfig.onnxruntime.use_cuda": True} if use_cuda else None
        self._eng = RapidOCR(params=params) if params else RapidOCR()

    def page_blocks(self, path: Path, page: int, dpi: int = DPI) -> list[RawBlock]:
        img = render(path, page, dpi)
        res = self._eng(np.array(img))
        scale = 72 / dpi
        out = []
        for box, txt, score in zip(res.boxes if res.boxes is not None else [], res.txts or [], res.scores or []):
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            out.append(RawBlock(page, "paragraph", txt, (min(xs) * scale, min(ys) * scale, max(xs) * scale, max(ys) * scale),
                                confidence=float(score)))
        out.sort(key=lambda b: (round(b.bbox[1] / 4), b.bbox[0]))
        return out

    def page_text(self, path: Path, page: int, dpi: int = DPI) -> str:
        """Lines in top-to-bottom, left-to-right order, joined by rows."""
        blocks = self.page_blocks(path, page, dpi)
        rows, cur, last = [], [], None
        for b in blocks:
            if last is not None and b.bbox[1] - last > 6:
                rows.append(" ".join(cur))
                cur = []
            cur.append(b.text)
            last = b.bbox[1]
        if cur:
            rows.append(" ".join(cur))
        return "\n".join(rows)
