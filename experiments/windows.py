"""Fixed text windows for E-03 to E-05: page text from the PDF layer, about 1,500 tokens (6,000 characters),
15% overlap (Document 05 B2). Deterministic, so every model sees identical input."""
import re

import pdfplumber

WINDOW_CHARS = 6000
OVERLAP = 0.15


def page_texts(path) -> dict[int, str]:
    with pdfplumber.open(path) as d:
        return {i: re.sub(r"\(cid:\d+\)", "", p.extract_text() or "") for i, p in enumerate(d.pages, 1)}


def windows(texts: dict[int, str], pages=None) -> list[dict]:
    """Each window records the pages it covers and character spans per page, so quotes can be traced."""
    seq = [(n, texts[n]) for n in sorted(texts) if pages is None or n in pages]
    full, spans, pos = "", [], 0
    for n, t in seq:
        spans.append((n, pos, pos + len(t)))
        full += t + "\n"
        pos = len(full)
    out, step, start = [], int(WINDOW_CHARS * (1 - OVERLAP)), 0
    while start < len(full):
        end = min(start + WINDOW_CHARS, len(full))
        pg = [n for n, a, b in spans if a < end and b > start]
        out.append({"id": f"w{len(out):03d}", "start": start, "end": end, "pages": pg, "text": full[start:end]})
        if end == len(full):
            break
        start += step
    return out
