"""Validates payloads against the published JSON Schemas in contracts/schemas (the agreed v1 contracts).

Format assertions (uuid, date-time) are on, following contract review finding CR-1.
"""
import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource


class Contracts:
    def __init__(self, contracts_dir: Path):
        reg, self.schemas = Registry(), {}
        for p in (contracts_dir / "schemas").glob("*.schema.json"):
            s = json.loads(p.read_text(encoding="utf-8"))
            self.schemas[p.name.removesuffix(".schema.json")] = s
            reg = reg.with_resource(s["$id"], Resource.from_contents(s))
        self.registry = reg

    @lru_cache(maxsize=None)
    def validator(self, name: str) -> Draft202012Validator:
        return Draft202012Validator(self.schemas[name], registry=self.registry, format_checker=FormatChecker())

    def errors(self, name: str, payload) -> list[dict]:
        return [{"path": "/".join(map(str, e.absolute_path)), "msg": e.message[:300]}
                for e in self.validator(name).iter_errors(payload)][:20]
