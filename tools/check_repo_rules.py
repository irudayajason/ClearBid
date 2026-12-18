"""Repository rules from docs/DEVELOPMENT_STANDARDS.md. Exit code 1 on any failure. Run from the repository root.

Usage: python tools/check_repo_rules.py [--branch <name>]
"""
import csv
import fnmatch
import re
import sys
from pathlib import Path

errs = []
# Quarantined until decision INT-01; it holds an outdated copy of the documentation.
SKIP = {Path("tender-platform-docs"), Path(".git"), Path(".venv"), Path("apps/api/.venv"), Path("apps/web/node_modules"),
        Path("apps/web/dist"), Path(".data"), Path("experiments/results")}
NAMES = {"jason", "mithun", "darshan", "nahyan"}
LABEL_COLS = {"file", "page", "machine_label", "human_label", "labeller"}


IGNORED = [l.strip().rstrip("/") for l in Path(".gitignore").read_text(encoding="utf-8").splitlines()
           if l.strip() and not l.startswith(("#", "!"))] if Path(".gitignore").exists() else []


def skipped(p):
    """Paths git would not commit are out of scope (the folder may not be a git repository yet)."""
    rel = p.as_posix()
    if any(p == s or s in p.parents for s in SKIP):
        return True
    return any(fnmatch.fnmatch(p.name, g) or fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(rel, g.replace("**/", "*"))
               or rel.startswith(g + "/") for g in IGNORED)


if "--branch" in sys.argv:
    b = sys.argv[sys.argv.index("--branch") + 1]
    m = re.fullmatch(r"([a-z]+)/(t-\d{3}|chore)-[a-z0-9-]+", b)
    if b != "main" and not (m and m.group(1) in NAMES):
        errs.append(f"Branch '{b}' does not match <name>/<task-id>-<slug>")

files = [p for p in Path(".").rglob("*") if p.is_file() and not skipped(p)]
for p in files:
    # Real tender PDFs and office files stay outside the repository; small cleared extracts go in fixtures/.
    if p.suffix.lower() in {".pdf", ".docx", ".xlsx", ".zip"} and "fixtures" not in p.parts:
        errs.append(f"Binary document outside fixtures/: {p}")
    if p.name.startswith(".env") and p.name != ".env.example":
        errs.append(f"Environment file committed: {p}")
    if p.suffix in {".md", ".py", ".yaml", ".yml", ".json", ".csv"} and p != Path("tools/check_repo_rules.py"):
        if re.search(r"\b(Methon|Nayan)\b", p.read_text(encoding="utf-8", errors="ignore"), re.I):
            errs.append(f"Misspelt team name in {p} (use Mithun, Nahyan)")

for p in Path("eval/labels").rglob("*.csv"):
    if skipped(p) or "templates" in p.parts:
        continue
    with p.open(encoding="utf-8") as f:
        head = set(next(csv.reader(f), []))
    if "page_triage.csv" in p.name and not LABEL_COLS <= head:
        errs.append(f"{p} lacks label columns {sorted(LABEL_COLS - head)}")

for e in errs:
    print("FAIL", e)
print(f"Repository rules: {len(errs)} failures")
sys.exit(1 if errs else 0)
