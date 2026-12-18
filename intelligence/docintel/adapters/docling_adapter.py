"""Docling adapter: the provisional primary parser (ADR-006).

OCR is off for pages with a text layer. With cfg.ocr (D-009) the pages are read from their image with RapidOCR, full page,
so Docling's layout and table models still find paragraphs and table cells."""
from importlib.metadata import version
from pathlib import Path

from .base import ParserConfig, RawBlock, RawCell, RawPage, RawParse, RawTable

KIND = {
    "title": "heading", "section_header": "heading", "text": "paragraph", "paragraph": "paragraph",
    "list_item": "list_item", "caption": "caption", "formula": "formula", "key_value_region": "form_field",
    "form": "form_field", "picture": "figure", "chart": "figure", "page_header": "header", "page_footer": "footer",
    "footnote": "paragraph", "code": "paragraph", "reference": "paragraph", "checkbox_selected": "form_field",
    "checkbox_unselected": "form_field", "document_index": "paragraph",
}


class DoclingAdapter:
    name = "docling"
    supports_ocr = True

    def __init__(self):
        self._conv = {}

    def _converter(self, cfg: ParserConfig):
        key = (cfg.ocr, cfg.tables, cfg.device)
        if key not in self._conv:
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption
            try:
                from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
            except ImportError:
                from docling.datamodel.pipeline_options import AcceleratorDevice, AcceleratorOptions
            opts = PdfPipelineOptions(do_ocr=cfg.ocr, do_table_structure=cfg.tables)
            if cfg.ocr:
                from docling.datamodel.pipeline_options import RapidOcrOptions
                opts.ocr_options = RapidOcrOptions(force_full_page_ocr=True)
            opts.accelerator_options = AcceleratorOptions(device=AcceleratorDevice.CUDA if cfg.device == "cuda" else AcceleratorDevice.CPU)
            self._conv[key] = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
        return self._conv[key]

    def parse(self, path: Path, pages: tuple[int, int] | None, cfg: ParserConfig) -> RawParse:
        conv = self._converter(cfg)
        res = conv.convert(str(path), page_range=pages) if pages else conv.convert(str(path))
        doc = res.document
        out = RawParse(self.name, version("docling"), {"ocr": cfg.ocr, "tables": cfg.tables, "device": cfg.device})
        heights = {}
        for no, pg in sorted(doc.pages.items()):
            heights[no] = pg.size.height
            out.pages.append(RawPage(no, float(pg.size.width), float(pg.size.height)))

        def box(prov):
            b = prov.bbox.to_top_left_origin(page_height=heights[prov.page_no])
            return (b.l, b.t, b.r, b.b)

        for item, level in doc.iterate_items():
            prov = item.prov[0] if getattr(item, "prov", None) else None
            if prov is None:
                continue
            label = str(getattr(item.label, "value", item.label))
            if label == "table":
                data = item.data
                cells = [RawCell(c.start_row_offset_idx, c.start_col_offset_idx, c.text.strip(), c.row_span, c.col_span,
                                 bool(c.column_header),
                                 (lambda b: (b.l, b.t, b.r, b.b))(c.bbox.to_top_left_origin(heights[prov.page_no])) if c.bbox else None)
                         for c in data.table_cells]
                out.tables.append(RawTable(prov.page_no, data.num_rows, data.num_cols, cells, box(prov)))
                continue
            text = getattr(item, "text", "") or ""
            out.blocks.append(RawBlock(prov.page_no, KIND.get(label, "paragraph"), text, box(prov), level))
        # Docling reports failed pages through the conversion status and errors.
        if str(res.status).lower().endswith("partial_success"):
            done = {p.page for p in out.pages}
            lo, hi = pages or (1, max(done, default=0))
            out.failed_pages = [n for n in range(lo, hi + 1) if n not in done]
        return out
