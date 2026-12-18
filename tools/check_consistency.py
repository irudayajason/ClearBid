"""Cross-document consistency checks. Exit code 1 on any failure. Run from the repository root."""
import csv
import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

# CR-1 (decision D-003): formats are asserted. jsonschema silently skips date-time without rfc3339-validator,
# so its absence is an error, not a quieter check.
try:
    import rfc3339_validator  # noqa: F401
except ImportError:
    sys.exit("rfc3339-validator is required for format checks: pip install rfc3339-validator")

errs, ok = [], []


def check(name, cond, detail=""):
    (ok if cond else errs).append(name + (f": {detail}" if detail and not cond else ""))


R = yaml.safe_load(Path("data/requirements.yaml").read_text(encoding="utf-8"))
X = yaml.safe_load(Path("data/extras.yaml").read_text(encoding="utf-8"))
FR = {r["id"]: r for r in R["functional"]}
NFR = {r["id"]: r for r in R["nonfunctional"]}
ALL = {**FR, **NFR}
OWN = {"Jason", "Mithun", "Darshan", "Nahyan"}
# Project files only: dependencies and local environments are not project documents.
EXCLUDE = {"data", "node_modules", ".venv", "dist", ".data", "results"}
md = {p: p.read_text(encoding="utf-8") for p in Path(".").rglob("*.md") if not EXCLUDE & set(p.parts)}
docs = sorted(Path(".").glob("[01][0-9]_*.md"))
check("Ten formal documents exist", len(docs) == 10, str(len(docs)))
for p in docs:
    t = md[p]
    for f in ["Document ID", "Version", "Status", "Date", "Owner", "Purpose", "Scope", "Related documents", "Assumptions", "References", "Revision history"]:
        check(f"{p.name} has {f}", f in t)

# Requirement ID consistency
for p, t in md.items():
    for m in set(re.findall(r"\b(?:FR-\d{2}|NFR-\d{2})\b", t)):
        check(f"Known ID {m} in {p}", m in ALL)
rtm = list(csv.DictReader(open("rtm/RTM.csv", encoding="utf-8")))
check("RTM covers every requirement", {r["Requirement ID"] for r in rtm} == set(ALL))
tc = list(csv.DictReader(open("testing/test_catalogue.csv", encoding="utf-8")))
ids = [t["Test ID"] for t in tc]
check("Test IDs unique", len(ids) == len(set(ids)))
check("Every test maps to a requirement", all(t["Requirement ID"] in ALL for t in tc))
for r in rtm:
    check(f"{r['Requirement ID']} has tests", r["Test case IDs"].strip() != "")
    for t in r["Test case IDs"].split():
        check(f"RTM test {t} exists", t in ids)
srs = md[Path("02_FINAL_SRS_V1.md")]
for i in FR:
    check(f"SRS defines {i}", f"### {i} " in srs)
for i in NFR:
    check(f"SRS defines {i}", f"| {i} |" in srs)
# Original IDs preserved
for i in [f"FR-{n:02d}" for n in range(1, 22)] + [f"NFR-{n:02d}" for n in range(1, 10)]:
    check(f"Original {i} preserved", i in ALL)

# Ownership
for r in ALL.values():
    check(f"{r['id']} has valid owner", r["own"] in OWN)
doc10 = md[Path("10_IMPLEMENTATION_ROADMAP_AND_TEAM_EXECUTION.md")]
tasks = {}
for l in doc10.splitlines():
    if re.match(r"\| T-\d{3} ", l):
        c = [x.strip() for x in l.strip("|").split("|")]
        tasks[c[0]] = c
for t, c in tasks.items():
    check(f"{t} owner valid", all(n.strip() in OWN for n in c[2].split(",")))
    for dep in re.findall(r"T-\d{3}", c[7]):
        check(f"{t} dependency {dep} exists", dep in tasks)
covered = set(re.findall(r"\b(?:FR-\d{2}|NFR-\d{2})\b", " ".join(c[6] for c in tasks.values())))
for r in R["functional"]:
    if r["rel"] == "R1" and r["pri"] == "Must":
        check(f"R1 Must {r['id']} scheduled in Document 10 tasks", r["id"] in covered)
for f in ["JASON", "MITHUN", "DARSHAN", "NAHYAN"]:
    p = Path(f"team_work_packages/{f}_WORK_PACKAGE.md")
    check(f"{p.name} exists", p.exists())
    t = p.read_text(encoding="utf-8")
    check(f"{p.name} has identity statement", "If I identify myself as Jason, Mithun, Darshan or Nahyan" in t)
for tid in set(re.findall(r"T-\d{3}", "\n".join(md.values()))):
    check(f"Task {tid} defined", tid in tasks)

# Release scope
blue = md[Path("01_PROJECT_BLUEPRINT.md")]
r1 = [r["id"] for r in R["functional"] if r["rel"] == "R1"]
check("Blueprint states 41 R1 requirements", f"{len(r1)} requirements" in blue, str(len(r1)))

# ADRs, open questions, risks, experiments
adr = {a["id"] for a in X["adrs"]}
for p, t in md.items():
    for a in set(re.findall(r"ADR-\d{3}", t)):
        check(f"{a} exists ({p})", a in adr)
reg = md[Path("registers/ASSUMPTIONS_AND_OPEN_QUESTIONS.md")]
for p, t in md.items():
    for o in set(re.findall(r"\b[OA]-\d{2}\b", t)):
        check(f"{o} registered ({p})", f"| {o} |" in reg or o in reg)
doc04 = md[Path("04_TECHNOLOGY_STACK_AND_EVALUATION.md")]
for p, t in md.items():
    for e in set(re.findall(r"\bE-\d{2}\b", t)):
        check(f"{e} defined ({p})", f"| {e} |" in doc04)
risk = md[Path("registers/RISK_REGISTER.md")]
for l in risk.splitlines():
    if re.match(r"\| R-\d{2} ", l):
        check(f"Risk owner valid {l[:8]}", l.strip("|").split("|")[-2].strip() in OWN)

# Schemas, examples, states
reg_s = Registry()
sch = {}
for p in Path("contracts/schemas").glob("*.json"):
    s = json.loads(p.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(s)
    sch[p.name.replace(".schema.json", "")] = s
    reg_s = reg_s.with_resource(s["$id"], Resource.from_contents(s))
for n, s in sch.items():
    p = Path(f"contracts/examples/{n}.example.json")
    check(f"Example exists for {n}", p.exists())
    if p.exists():
        e = list(Draft202012Validator(s, registry=reg_s, format_checker=FormatChecker()).iter_errors(json.loads(p.read_text(encoding="utf-8"))))
        check(f"Example valid for {n}", not e, str(e[:1]))
doc07 = md[Path("07_WORKFLOW_AND_BUSINESS_PROCESS_DESIGN.md")]
for st in sch["tender"]["properties"]["state"]["enum"]:
    check(f"Tender state {st} in Document 07", st in doc07)
api = yaml.safe_load(Path("contracts/openapi.yaml").read_text(encoding="utf-8"))
for st in api["components"]["schemas"]["Task"]["properties"]["state"]["enum"]:
    check(f"Task state {st} in Document 07", st in doc07)


def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "$ref":
                yield v
            else:
                yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


for ref in set(walk(api)):
    if ref.startswith("schemas/"):
        check(f"OpenAPI ref {ref}", Path("contracts", ref).exists())
    elif ref.startswith("#/"):
        n = api
        for k in ref[2:].split("/"):
            n = n.get(k, {})
        check(f"OpenAPI ref {ref}", n != {})
ops = [o["operationId"] for v in api["paths"].values() for k, o in v.items() if isinstance(o, dict) and "operationId" in o]
check("OpenAPI operationIds unique", len(ops) == len(set(ops)))
doc06 = md[Path("06_DATABASE_AND_API_SPECIFICATION.md")]
for n in sch:
    check(f"Schema {n} listed in Document 06", n in doc06)
# Technology versions must agree
for k, v in {"Docling": "2.145.0", "PostgreSQL": "18"}.items():
    check(f"{k} version in Document 04", v in doc04)
for p, t in md.items():
    for v in re.findall(r"PostgreSQL (\d+)", t):
        check(f"PostgreSQL version in {p}", v == "18", v)

# Banned claims and placeholders
for p, t in md.items():
    check(f"No placeholder in {p}", not re.search(r"\bTBD\b|\bTODO\b|lorem", t, re.I))
    if p.suffix == ".md" and p.name != "CROSS_DOCUMENT_CONSISTENCY.md":
        check(f"No validated claim in {p}", not re.search(r"benchmark[- ]validated(?! )|has been approved", t.replace("None is benchmark-validated", "").replace("Do not claim", "").replace("No gate has been approved", "")))
# Relative links
for p, t in md.items():
    for link in re.findall(r"\]\(([^)#]+\.(?:md|csv|yaml))\)", t):
        if not link.startswith("http"):
            check(f"Link {link} in {p}", (p.parent / link).exists())

print(f"PASS {len(ok)} checks, FAIL {len(errs)}")
for e in sorted(set(errs))[:60]:
    print(" FAIL:", e)
sys.exit(1 if errs else 0)
