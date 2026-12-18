"""Audit service (T-304). Events are written in the same transaction as the change they describe, so a failed
audit write rolls the change back (Document 03 section 11). The database enforces append-only and the hash chain.
Never put document text in before/after: identifiers, states and metadata only.
"""
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from .db import rows


def record(c: Connection, org_id: str, actor: tuple[str, str], action: str, entity_type: str, entity_id: str,
           before: dict | None = None, after: dict | None = None, trace_id: str | None = None):
    c.execute(text("""INSERT INTO audit_event (organization_id, actor_type, actor_id, action, entity_type, entity_id, before, after, trace_id, prev_hash, hash)
                      VALUES (:o, :at, :ai, :a, :et, :ei, CAST(:b AS jsonb), CAST(:af AS jsonb), :t, '', '')"""),
              {"o": org_id, "at": actor[0], "ai": actor[1], "a": action, "et": entity_type, "ei": str(entity_id),
               "b": json.dumps(before, default=str) if before is not None else None,
               "af": json.dumps(after, default=str) if after is not None else None, "t": trace_id})


def verify_chain(c: Connection) -> dict:
    """Recompute the chain for the current organisation. Returns the first broken event id, if any."""
    evs = rows(c, """SELECT id, prev_hash, hash, encode(digest(prev_hash || '|' || organization_id || '|' || occurred_at || '|' || actor_type || '|' ||
                     actor_id || '|' || action || '|' || entity_type || '|' || entity_id || '|' || coalesce(before::text, '') || '|' ||
                     coalesce(after::text, ''), 'sha256'), 'hex') AS recomputed FROM audit_event ORDER BY id""")
    prev = "0" * 64
    for e in evs:
        if e["prev_hash"] != prev or e["recomputed"] != e["hash"]:
            return {"ok": False, "events": len(evs), "broken_at": e["id"]}
        prev = e["hash"]
    return {"ok": True, "events": len(evs), "broken_at": None}
