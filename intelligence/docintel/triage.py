"""Page triage (T-101, Document 05 A2): decide the text source for every page before parsing.

Deterministic signals only. The flag vocabulary follows contract review finding CR-2 (proposed, not yet agreed).
"""
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

MIN_CHARS = 20          # below this a page has no usable text layer
GARBLED_GLYPHS = 5      # CID or private-use glyphs before the layer is called garbled
LONG_WORD = 28          # Document 05: words over 28 letters suggest merged words
LONG_WORD_RATE = 0.02


@dataclass
class PageTriage:
    page: int
    width: float
    height: float
    rotation: int
    chars: int
    text_source: str            # native, ocr, none (CDR enum); "mixed" is CR-3, not in the contract yet
    flags: list[str] = field(default_factory=list)
    score: float = 1.0


def triage_page(p, number: int, text: str | None = None) -> PageTriage:
    text = p.extract_text() or "" if text is None else text
    chars = len(text.strip())
    cid = text.count("(cid:")
    pua = sum(1 for ch in text if unicodedata.category(ch) in ("Co", "Cn"))
    deva = sum(1 for ch in text if "ऀ" <= ch <= "ॿ")
    words = text.split()
    long_rate = sum(len(w) > LONG_WORD for w in words) / max(len(words), 1)
    page_area = float(p.width * p.height) or 1.0
    big_image = any((i["x1"] - i["x0"]) * (i["bottom"] - i["top"]) > 0.6 * page_area for i in p.images)
    t = PageTriage(number, float(p.width), float(p.height), int(p.rotation or 0), chars, "native")
    if chars < MIN_CHARS:
        t.text_source, t.score = "ocr", 0.0
        t.flags.append("no_text_layer")
    elif big_image and chars < 200:
        t.text_source, t.score = "ocr", 0.3
        t.flags.append("mostly_image")
    if cid > GARBLED_GLYPHS or pua > GARBLED_GLYPHS:
        t.flags += ["garbled_text_layer", "cid_glyphs" if cid > GARBLED_GLYPHS else "private_use_glyphs"]
        t.score = min(t.score, 0.6)
    if deva and re.search(r"[A-Za-z]", text):
        t.flags.append("mixed_script")
    if long_rate > LONG_WORD_RATE:
        t.flags.append("merged_words")
        t.score = min(t.score, 0.7)
    if t.rotation:
        t.flags.append("rotated")
    return t


def triage(path: Path, texts: dict[int, str] | None = None) -> list[PageTriage]:
    """Per-page triage. `texts` is the text layer already read (KI-11), so it is not extracted a second time."""
    with pdfplumber.open(path) as d:
        return [triage_page(p, i, (texts or {}).get(i)) for i, p in enumerate(d.pages, 1)]
