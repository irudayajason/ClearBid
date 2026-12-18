"""Generates team_work_packages/*.md from data/work_packages.yaml, the requirements file and Document 10."""
import re
from pathlib import Path

import yaml

W = yaml.safe_load(Path("data/work_packages.yaml").read_text(encoding="utf-8"))
R = yaml.safe_load(Path("data/requirements.yaml").read_text(encoding="utf-8"))
doc10 = Path("10_IMPLEMENTATION_ROADMAP_AND_TEAM_EXECUTION.md").read_text(encoding="utf-8")
tasks = [[c.strip() for c in l.strip("|\n").split("|")] for l in doc10.splitlines() if re.match(r"\| T-\d{3} ", l)]
RULE = ('**"If I identify myself as Jason, Mithun, Darshan or Nahyan, use only my assigned work package as the '
        'implementation ownership baseline. Do not take over another member\'s assigned scope or modify shared '
        'contracts without review and approval."**')


def bullets(x):
    return "\n".join(f"- {i}" for i in x)


for name, p in W.items():
    frs = [r for r in R["functional"] if r["own"] == name]
    nfrs = [r for r in R["nonfunctional"] if r["own"] == name]
    mine = [t for t in tasks if name in t[2]]
    frt = "\n".join(f"| {r['id']} | {r['title']} | {r['pri']} | {r['rel']} | {r['ac']} | TC-{r['id']}-P, TC-{r['id']}-N |" for r in frs)
    nt = "\n".join(f"| {r['id']} | {r['title']} | {r['metric']} |" for r in nfrs)
    tt = "\n".join(f"| {t[0]} | {t[1]} | {t[4]} | {t[5]} | {t[6]} | {t[7]} |" for t in mine)
    doc = f"""# {name.upper()} WORK PACKAGE

Status: Proposed, pending Gate 6. Team: {p['team']}.

{RULE}

## 1. Objective

{p['objective']}

## 2. Module ownership

{bullets(p['owns'])}

## 3. Features to implement

| ID | Feature | Priority | Release | Acceptance criteria | Tests |
|---|---|---|---|---|---|
{frt}

**Quality attributes you own:**

| ID | Attribute | Target (proposed) |
|---|---|---|
{nt}

## 4. Not owned

{bullets(p['not_owned'])}

## 5. Contracts and module boundaries

- **Inputs:** {p['inputs']}
- **Outputs:** {p['outputs']}
- **Allowed paths:** {', '.join('`' + x + '`' for x in p['paths'])}
- **Read-only unless reviewed:** `contracts/`, `ADRs/`, the numbered documents, other members' paths

## 6. Dependencies

{p['deps']}

## 7. What you can build immediately

{p['mocks']}

## 8. Must be coordinated

{p['coord']}

## 9. Phases

{p['phases']}

## 10. Ordered tasks

| Task | Title | Week | Size | Requirements | Depends on |
|---|---|---|---|---|---|
{tt}

## 11. Decisions already made

{p['decided']}. These are Proposed ADRs, so follow them unless a reviewed ADR changes them.

## 12. Decisions needing approval

{p['pending']}

## 13. Acceptance criteria for this package

{bullets(p['accept'])}

## 14. Unit tests

{bullets(p['unit'])}

## 15. Integration tests

{bullets(p['integ'])}

## 16. Test fixtures

{p['fixtures']}; see `testing/FIXTURES.md`.

## 17. Performance criteria

{p['perf']}

## 18. Expected artifacts

{p['artifacts']}

## 19. Git and pull requests

Branch `{p['branch']}/<task-id>-<slug>` from `main`. Keep pull requests small. Include requirement IDs, test evidence and any RTM effect. One review is needed; shared interfaces need a reviewer from the other team.

## 20. Documentation

{p['docs']}; update Document 08 evidence and any affected ADR.

## 21. Definition of Done

Use Document 10, section 3. A feature that only works on your laptop is not done.

## 22. Final demonstration

{p['demo']}

## 23. For your AI coding agent

Read `agents/AGENT_PROJECT_CONTEXT.md`, then the other agent rules, then this file. Stop and ask a human before changing anything outside your allowed paths.
"""
    Path("team_work_packages").mkdir(exist_ok=True)
    Path(f"team_work_packages/{name.upper()}_WORK_PACKAGE.md").write_text(doc, encoding="utf-8")
    print(name, len(frs), "FR", len(mine), "tasks")
