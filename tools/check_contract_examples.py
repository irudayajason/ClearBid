"""Negative contract tests: every file in contracts/examples/invalid/ must fail its schema. Exit code 1 otherwise.

File names are <schema>.<case>.invalid.json. Valid examples are checked by check_consistency.py.
"""
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

# CR-1 (decision D-003): formats are asserted. jsonschema silently skips date-time without rfc3339-validator,
# so its absence is an error, not a quieter check.
try:
    import rfc3339_validator  # noqa: F401
except ImportError:
    sys.exit("rfc3339-validator is required for format checks: pip install rfc3339-validator")

reg, sch = Registry(), {}
for p in Path("contracts/schemas").glob("*.schema.json"):
    s = json.loads(p.read_text(encoding="utf-8"))
    sch[p.name.removesuffix(".schema.json")] = s
    reg = reg.with_resource(s["$id"], Resource.from_contents(s))

bad = 0
cases = sorted(Path("contracts/examples/invalid").glob("*.invalid.json"))
for p in cases:
    name = p.name.split(".")[0]
    errors = list(Draft202012Validator(sch[name], registry=reg, format_checker=FormatChecker()).iter_errors(json.loads(p.read_text(encoding="utf-8"))))
    if errors:
        print(f"ok   {p.name}: rejected ({errors[0].message[:80]})")
    else:
        bad += 1
        print(f"FAIL {p.name}: accepted by {name} schema")
print(f"Negative contract examples: {len(cases) - bad} rejected, {bad} wrongly accepted")
sys.exit(1 if bad or not cases else 0)
