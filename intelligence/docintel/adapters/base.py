"""Parser adapter interface (T-102, Document 05 A3, NFR-13).

A parser returns a RawParse in neutral form; cdr.normalize turns it into the canonical-document contract,
so swapping a parser touches only its adapter. Coordinates are PDF points, origin top-left.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

BBox = tuple[float, float, float, float] | None


@dataclass
class RawBlock:
    page: int
    kind: str           # CDR block type: heading, paragraph, list_item, caption, formula, form_field, figure, header, footer
    text: str
    bbox: BBox = None
    level: int | None = None
    confidence: float | None = None     # OCR engine score; None for native text


@dataclass
class RawCell:
    row: int
    col: int
    text: str
    rowspan: int = 1
    colspan: int = 1
    is_header: bool = False
    bbox: BBox = None


@dataclass
class RawTable:
    page: int
    n_rows: int
    n_cols: int
    cells: list[RawCell]
    bbox: BBox = None


@dataclass
class RawPage:
    page: int
    width: float
    height: float
    rotation: int = 0


@dataclass
class RawParse:
    parser: str
    version: str
    config: dict
    pages: list[RawPage] = field(default_factory=list)
    blocks: list[RawBlock] = field(default_factory=list)   # in reading order
    tables: list[RawTable] = field(default_factory=list)
    failed_pages: list[int] = field(default_factory=list)


@dataclass
class ParserConfig:
    ocr: bool = False
    tables: bool = True
    device: str = "cpu"     # cpu or cuda


class ParserAdapter(Protocol):
    name: str

    def parse(self, path: Path, pages: tuple[int, int] | None, cfg: ParserConfig) -> RawParse: ...
