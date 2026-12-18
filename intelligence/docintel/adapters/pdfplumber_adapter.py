"""pdfplumber adapter: the fallback parser (Document 04). Lines are grouped into blocks by vertical gap."""
from importlib.metadata import version
from pathlib import Path

import pdfplumber

from .base import ParserConfig, RawBlock, RawCell, RawPage, RawParse, RawTable

GAP = 1.6   # a gap larger than this many line heights starts a new block


class PdfplumberAdapter:
    name = "pdfplumber"

    def parse(self, path: Path, pages: tuple[int, int] | None, cfg: ParserConfig) -> RawParse:
        out = RawParse(self.name, version("pdfplumber"), {"gap": GAP, "tables": cfg.tables})
        with pdfplumber.open(path) as d:
            lo, hi = pages or (1, len(d.pages))
            for n in range(lo, hi + 1):
                p = d.pages[n - 1]
                out.pages.append(RawPage(n, float(p.width), float(p.height), int(p.rotation or 0)))
                try:
                    tables = p.find_tables() if cfg.tables else []
                    boxes = [t.bbox for t in tables]
                    for t in tables:
                        rows = t.extract()
                        cells = [RawCell(r, c, (v or "").strip(), is_header=(r == 0))
                                 for r, row in enumerate(rows) for c, v in enumerate(row) if v is not None]
                        out.tables.append(RawTable(n, len(rows), max((len(r) for r in rows), default=0), cells, tuple(t.bbox)))
                    out.blocks += self._blocks(p, n, boxes)
                except Exception:
                    out.failed_pages.append(n)
        return out

    @staticmethod
    def _blocks(p, n, table_boxes):
        def in_table(l):
            return any(b[0] - 1 <= l["x0"] and l["x1"] <= b[2] + 1 and b[1] - 1 <= l["top"] and l["bottom"] <= b[3] + 1 for b in table_boxes)

        lines = [l for l in p.extract_text_lines() if l["text"].strip() and not in_table(l)]
        blocks, cur = [], []
        for l in lines:
            h = max(l["bottom"] - l["top"], 1)
            if cur and l["top"] - cur[-1]["bottom"] > GAP * h:
                blocks.append(cur)
                cur = []
            cur.append(l)
        if cur:
            blocks.append(cur)
        return [RawBlock(n, "paragraph", " ".join(l["text"].strip() for l in b),
                         (min(l["x0"] for l in b), b[0]["top"], max(l["x1"] for l in b), b[-1]["bottom"])) for b in blocks]
