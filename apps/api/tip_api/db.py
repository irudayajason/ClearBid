"""Database access as tip_app. Every organisation-scoped transaction sets app.org_id first, so RLS applies."""
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection


class Database:
    def __init__(self, dsn: str):
        self.engine = create_engine(dsn, pool_pre_ping=True, future=True)

    @contextmanager
    def org(self, org_id: str):
        with self.engine.begin() as c:
            c.execute(text("SELECT set_config('app.org_id', :o, true)"), {"o": str(org_id)})
            yield c

    @contextmanager
    def anon(self):
        with self.engine.begin() as c:
            yield c


def rows(c: Connection, sql: str, **p) -> list[dict]:
    return [dict(r._mapping) for r in c.execute(text(sql), p)]


def one(c: Connection, sql: str, **p) -> dict | None:
    r = c.execute(text(sql), p).first()
    return dict(r._mapping) if r else None
