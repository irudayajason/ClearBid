"""CDR normaliser (T-105): RawParse plus page triage to a canonical-document v1 payload.

Section paths come from heading blocks. Tables that continue across pages are joined when the next table
starts at the top of the next page with the same column count; the join gets a continuation confidence.
"""
import hashlib
import json
import uuid
from pathlib import Path

from .adapters.base import RawParse
from .sections import Leveller
from .triage import PageTriage

SCHEMA_VERSION = "1.0.0"
TOP_FRACTION = 0.25     # a continued table starts in the top quarter of the next page


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _join_tables(raw: RawParse, heights: dict[int, float]):
    groups = []
    for t in sorted(raw.tables, key=lambda t: (t.page, t.bbox[1] if t.bbox else 0)):
        prev = groups[-1] if groups else None
        if (prev and t.page == prev[-1].page + 1 and t.n_cols == prev[-1].n_cols and t.bbox
                and t.bbox[1] < TOP_FRACTION * heights.get(t.page, 842)):
            prev.append(t)
        else:
            groups.append([t])
    return groups


def _section_at(marks, pos) -> list[str]:
    """Section path of the last heading before a position (page, top)."""
    path = []
    for at, sp in marks:
        if at <= pos:
            path = sp
        else:
            break
    return list(path)


def normalize(raw: RawParse, path: Path, triage: list[PageTriage], document_version_id: str | None = None) -> dict:
    tri = {t.page: t for t in triage}
    heights = {p.page: p.height for p in raw.pages}
    pages = []
    for p in raw.pages:
        t = tri.get(p.page)
        pages.append({"page": p.page, "width": p.width, "height": p.height, "rotation": p.rotation,
                      "text_source": t.text_source if t else "native",
                      "quality": {"score": t.score if t else 1.0, "flags": t.flags if t else []}})
    blocks, section, order, leveller, marks = [], [], {}, Leveller(), []
    for b in raw.blocks:
        if b.kind == "heading" and b.text.strip():
            # Depth from the heading's numbering (sections.py); parsers' own levels are flat for tenders.
            level = leveller.level(b.text)
            section = section[:level - 1] + [b.text.strip()[:200]]
            marks.append(((b.page, b.bbox[1] if b.bbox else 0), list(section)))
        order[b.page] = order.get(b.page, 0) + 1
        blocks.append({"block_id": f"b-{b.page}-{order[b.page]}", "type": b.kind, "page": b.page, "order": order[b.page],
                       "bbox": list(b.bbox) if b.bbox else None, "text": b.text, "section_path": list(section),
                       "confidence": b.confidence})
    tables = []
    for i, g in enumerate(_join_tables(raw, heights), 1):
        cells, offset = [], 0
        for k, t in enumerate(g):
            for c in t.cells:
                if k and c.is_header:     # repeated header on a continuation page
                    continue
                cells.append({"row": c.row + offset, "col": c.col, "rowspan": c.rowspan, "colspan": c.colspan, "text": c.text,
                              "page": t.page, "bbox": list(c.bbox) if c.bbox else None, "is_header": c.is_header})
            offset += t.n_rows
        tables.append({"table_id": f"t-{g[0].page}-{i}", "pages": [t.page for t in g],
                       "n_rows": max((c["row"] for c in cells), default=-1) + 1, "n_cols": g[0].n_cols, "cells": cells,
                       "continuation_confidence": (0.8 if len(g) > 1 else None),
                       "section_path": _section_at(marks, (g[0].page, g[0].bbox[1] if g[0].bbox else 0))})
    done = {p.page for p in raw.pages} - set(raw.failed_pages)
    return {
        "schema_version": SCHEMA_VERSION,
        "document_version_id": document_version_id or str(uuid.uuid4()),
        "sha256": _sha256(path),
        "parser": {"name": raw.parser, "version": raw.version,
                   "config_hash": hashlib.sha256(json.dumps(raw.config, sort_keys=True).encode()).hexdigest()[:16]},
        "pages": pages,
        "blocks": blocks,
        "tables": tables,
        "coverage": {"pages_total": len(raw.pages), "pages_ok": len(done), "failed_pages": sorted(raw.failed_pages)},
    }
