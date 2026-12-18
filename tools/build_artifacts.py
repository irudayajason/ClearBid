"""Generates the SRS, Document 08, RTM, test catalogue and ADR files from data/*.yaml.

Run from the repository root: python tools/build_artifacts.py
Do not edit generated files by hand; edit data/ and rerun.
"""
import csv
from pathlib import Path

import yaml

ROOT = Path(".")
D = yaml.safe_load((ROOT / "data/requirements.yaml").read_text(encoding="utf-8"))
X = yaml.safe_load((ROOT / "data/extras.yaml").read_text(encoding="utf-8"))
FR, NFR = D["functional"], D["nonfunctional"]
CLS = {"CSR": "Confirmed stakeholder requirement", "SRS": "SRS-derived", "CLR": "Clarification from meeting",
       "OBS": "Sample-derived observation", "PIM": "Proposed improvement"}
SEV = {"Must": "Critical", "Should": "Major", "Could": "Minor"}
FIX = "Fixture chosen per testing/FIXTURES.md"

tests = []
for r in FR:
    tests.append(dict(id=f"TC-{r['id']}-P", req=r["id"], obj=f"Verify: {r['title']}", pre=r["pre"], input=r["in"],
                      steps=f"1. Arrange the precondition. 2. Actor ({r['actor']}) performs the action. 3. Inspect the output and audit trail.",
                      expected=r["ac"], cond="All acceptance criteria hold", sev=SEV[r["pri"]]))
    tests.append(dict(id=f"TC-{r['id']}-N", req=r["id"], obj=f"Exception handling: {r['title']}", pre=r["pre"],
                      input="Invalid, missing or conflicting input for this feature",
                      steps="1. Arrange the exception. 2. Perform the action. 3. Inspect the error, state and audit trail.",
                      expected=r["exc"], cond="Defined behaviour occurs and no data is lost or falsely advanced", sev=SEV[r["pri"]]))
for r in NFR:
    tests.append(dict(id=f"TC-{r['id']}", req=r["id"], obj=f"Measure {r['title']}", pre="Release candidate deployed",
                      input=FIX, steps=f"Run: {r['method']}", expected=r["metric"], cond="Metric met, or a written waiver", sev="Critical"))
tests += X["extra_tests"]

idx = {}
for t in tests:
    idx.setdefault(t["req"], []).append(t["id"])

# RTM
Path("rtm").mkdir(exist_ok=True)
with open("rtm/RTM.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["Requirement ID", "Title", "Priority", "Release", "Classification", "Design component",
                "Implementation module", "Owner", "Test case IDs", "Test execution result", "Acceptance status"])
    for r in FR:
        w.writerow([r["id"], r["title"], r["pri"], r["rel"], CLS[r["cls"]], r["comp"], r["mod"], r["own"],
                    " ".join(idx[r["id"]]), "Not run", "Not accepted"])
    for r in NFR:
        w.writerow([r["id"], r["title"], "Must", r["rel"], "Proposed improvement" if int(r["id"][4:]) > 9 else "SRS-derived",
                    "Cross-cutting", "Cross-cutting", r["own"], " ".join(idx[r["id"]]), "Not run", "Not accepted"])

# Test catalogue
Path("testing").mkdir(exist_ok=True)
cols = ["id", "req", "obj", "pre", "input", "steps", "expected", "cond", "sev"]
heads = ["Test ID", "Requirement ID", "Objective", "Preconditions", "Input data", "Steps", "Expected result",
         "Pass/fail condition", "Severity if failed"]
with open("testing/test_catalogue.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(heads)
    for t in tests:
        w.writerow([t[c] for c in cols])
md = ["# Test Case Catalogue", "", f"Generated from `data/`. {len(tests)} cases. None have been executed.", ""]
for t in tests:
    md += [f"### {t['id']}", "", f"- **Requirement:** {t['req']}", f"- **Objective:** {t['obj']}",
           f"- **Preconditions:** {t['pre']}", f"- **Input:** {t['input']}", f"- **Steps:** {t['steps']}",
           f"- **Expected:** {t['expected']}", f"- **Pass/fail:** {t['cond']}", f"- **Severity:** {t['sev']}", ""]
Path("testing/TEST_CATALOGUE.md").write_text("\n".join(md), encoding="utf-8")

# SRS
out = [Path("data/srs_head.md").read_text(encoding="utf-8")]
for r in FR:
    out.append(f"""### {r['id']} {r['title']}

| Attribute | Value |
|---|---|
| Priority | {r['pri']} |
| Release | {r['rel']} |
| Origin | {r['origin']} |
| Classification | {CLS[r['cls']]} |
| Actor | {r['actor']} |
| Preconditions | {r['pre']} |
| Expected behaviour | {r['behavior']} |
| Inputs | {r['in']} |
| Outputs | {r['out']} |
| Exceptional scenarios | {r['exc']} |
| Acceptance criteria | {r['ac']} |
| Related tests | {', '.join(idx[r['id']])} |
| Dependencies | {r['deps'] or 'None'} |
""")
out.append("## 6. Non-functional requirements\n\nTargets are proposals until Gate 1.\n\n| ID | Attribute | Measurable requirement | Verification | Test | Owner |\n|---|---|---|---|---|---|")
for r in NFR:
    out.append(f"| {r['id']} | {r['title']} | {r['metric']} | {r['method']} | {', '.join(idx[r['id']])} | {r['own']} |")
tail = Path("data/srs_tail.md").read_text(encoding="utf-8")
for rel in ("R1", "R2", "R3"):
    tail = tail.replace("{" + rel + "}", ", ".join(r["id"] for r in FR if r["rel"] == rel))
out.append(tail)
Path("02_FINAL_SRS_V1.md").write_text("\n".join(out), encoding="utf-8")

# Document 08
ht = Path("data/testing_head.md").read_text(encoding="utf-8")
ext = ["| Test | Requirement | Objective | Severity |", "|---|---|---|---|"]
ext += [f"| {t['id']} | {t['req']} | {t['obj']} | {t['sev']} |" for t in X["extra_tests"]]
Path("08_TESTING_VALIDATION_AND_RTM.md").write_text(ht + "\n### Named negative and exceptional cases\n\n" + "\n".join(ext) + "\n", encoding="utf-8")

# ADRs
Path("ADRs").mkdir(exist_ok=True)
for a in X["adrs"]:
    body = f"""# {a['id']}: {a['title']}

- **Status:** Proposed
- **Validation status:** {a['valid']}
- **Date:** 2 November 2026
- **Supersedes:** {a.get('sup', 'None')}

## Context

{a['ctx']}

## Problem

{a['prob']}

## Options

{chr(10).join('- ' + o for o in a['opts'])}

## Decision

{a['dec']}

## Rationale

{a['why']}

## Trade-offs

{a['trade']}

## Consequences

{a['cons']}
"""
    (ROOT / "ADRs" / f"{a['id']}-{a['slug']}.md").write_text(body, encoding="utf-8")
idxl = ["# Architecture Decision Records", "", "All are Proposed until Gates 2 and 3. None is benchmark-validated.", "",
        "| ID | Decision | Validation |", "|---|---|---|"]
idxl += [f"| [{a['id']}]({a['id']}-{a['slug']}.md) | {a['title']} | {a['valid']} |" for a in X["adrs"]]
Path("ADRs/README.md").write_text("\n".join(idxl) + "\n", encoding="utf-8")
print(len(tests), "tests;", len(X["adrs"]), "ADRs")
