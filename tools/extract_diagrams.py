"""Copies each Mermaid block from the documents into diagrams/ as editable source."""
import re
from pathlib import Path

n = 0
for p in sorted(Path(".").glob("[01][0-9]_*.md")):
    t = p.read_text(encoding="utf-8")
    for i, m in enumerate(re.finditer(r"```mermaid\n(.*?)```", t, re.S), 1):
        Path("diagrams").mkdir(exist_ok=True)
        Path(f"diagrams/{p.name[:2]}_{i:02d}.mmd").write_text(m.group(1), encoding="utf-8")
        n += 1
print(n, "diagrams")
