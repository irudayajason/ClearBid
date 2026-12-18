"""Section hierarchy from heading text (Document 05 A3: section_path from number patterns; original label kept).

Docling marks most tender headings as one level, so depth comes from the numbering instead:
"1." and "1" -> 1, "1.5" -> 2, "2.2.17" -> 3; "Annexure 02 ..." starts a top level, and the annexure's own numbered
sections and "Section 3 ..." divisions nest under it (outside an annexure a division is top level); an unnumbered
heading ("Payment Protection Clause", "A. License Cost") nests one level under the last numbered one. A single
number is a chapter only when it is the next chapter ("2." after "1.x"); otherwise ("4. Retention Amount" inside
1.11) it is a numbered item and nests too. Only chapter headings move the chapter count; an annexure restarts it.
"""
import re

NUMBERED = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s+\S")
TOP_LEVEL = re.compile(r"^\s*(annexure|appendix|schedule)\b", re.I)
DIVISION = re.compile(r"^\s*(section|part|chapter)\s+\d", re.I)
MAX_DEPTH = 5


class Leveller:
    """Keeps the numbering state while headings are read in order."""

    def __init__(self):
        self.base = 0              # 1 inside an annexure: its numbered sections sit one level under it
        self.last_numbered = 0     # level of the last numbered heading
        self.chapter = 0           # last chapter number at this base

    def _at(self, depth: int) -> int:
        return min(self.base + depth, MAX_DEPTH)

    def level(self, text: str) -> int:
        if TOP_LEVEL.match(text):
            self.base, self.last_numbered, self.chapter = 1, 1, 0
            return 1
        if DIVISION.match(text):
            self.last_numbered, self.chapter = self._at(1), 0
            return self.last_numbered
        m = NUMBERED.match(text)
        if not m:
            return min(self.last_numbered + 1, MAX_DEPTH)
        parts = m.group(1).split(".")
        if len(parts) == 1:
            n = int(parts[0])
            if self.chapter and n != self.chapter + 1:          # a numbered item, not the next chapter
                return min(self.last_numbered + 1, MAX_DEPTH)
            self.chapter = n
            self.last_numbered = self._at(1)
            return self.last_numbered
        self.last_numbered = self._at(len(parts))           # sub-sections never move the chapter count
        return self.last_numbered


def assign(headings: list[str]) -> list[int]:
    lv = Leveller()
    return [lv.level(h) for h in headings]


def outline(cdr: dict) -> list[dict]:
    """Headings in reading order with their level and page, for the document outline."""
    heads = [b for b in cdr["blocks"] if b["type"] == "heading" and b["text"].strip()]
    return [{"title": b["text"].strip()[:200], "level": lvl, "page": b["page"], "block_id": b["block_id"]}
            for b, lvl in zip(heads, assign([b["text"] for b in heads]))]
