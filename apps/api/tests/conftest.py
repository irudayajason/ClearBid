"""Integration tests against a real PostgreSQL (RLS cannot be tested on SQLite).

Needs TIP_OWNER_DSN and TIP_APP_DSN pointing at the compose database. A throwaway database tip_test_<random> is
created, migrated with Alembic and dropped afterwards.
"""
import os
import secrets
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]
API = ROOT / "apps" / "api"
sys.path[:0] = [str(API), str(ROOT / "intelligence"), str(ROOT / "tools")]

from tip_api.config import Settings  # noqa: E402
from tip_api.main import create_app  # noqa: E402
from tip_api.security import hash_password, new_token, token_hash  # noqa: E402

PASSWORD = "test-" + secrets.token_hex(6)


def _swap_db(dsn: str, name: str) -> str:
    return make_url(dsn).set(database=name).render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def dbs(tmp_path_factory):
    owner, app = os.environ["TIP_OWNER_DSN"], os.environ["TIP_APP_DSN"]
    name = f"tip_test_{secrets.token_hex(4)}"
    admin = create_engine(owner, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"CREATE DATABASE {name}"))
    owner_t, app_t = _swap_db(owner, name), _swap_db(app, name)
    from alembic import command
    from alembic.config import Config
    os.environ["TIP_OWNER_DSN_BACKUP"] = owner
    os.environ["TIP_OWNER_DSN"] = owner_t
    cfg = Config(str(API / "alembic.ini"))
    cfg.set_main_option("script_location", str(API / "migrations"))
    command.upgrade(cfg, "head")
    os.environ["TIP_OWNER_DSN"] = owner
    yield {"owner": owner_t, "app": app_t, "storage": tmp_path_factory.mktemp("files"), "alembic": cfg, "name": name}
    eng = create_engine(owner_t)
    eng.dispose()
    with admin.connect() as c:
        c.execute(text(f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{name}' AND pid <> pg_backend_pid()"))
        c.execute(text(f"DROP DATABASE IF EXISTS {name}"))


@pytest.fixture(scope="session")
def owner(dbs):
    return create_engine(dbs["owner"])


@pytest.fixture(scope="session")
def app(dbs):
    return create_app(Settings(app_dsn=dbs["app"], storage_dir=dbs["storage"], contracts_dir=ROOT / "contracts", lease_seconds=300))


@pytest.fixture(scope="session")
def contracts(app):
    return app.state.contracts


def make_org(owner, roles_by_email: dict[str, list[str]], worker_caps=("parse_document", "extract_requirements")):
    tag = uuid.uuid4().hex[:6]
    with owner.begin() as c:
        oid = c.execute(text("INSERT INTO organization (name) VALUES (:n) RETURNING id"), {"n": f"org-{tag}"}).scalar_one()
        users = {}
        for local, roles in roles_by_email.items():
            email = f"{local}-{tag}@example.test"
            uid = c.execute(text("INSERT INTO app_user (organization_id, email, display_name, password_hash) VALUES (:o, :e, :n, :h) RETURNING id"),
                            {"o": oid, "e": email, "n": local.title(), "h": hash_password(PASSWORD)}).scalar_one()
            for r in roles:
                c.execute(text("INSERT INTO user_role VALUES (:u, :r)"), {"u": uid, "r": r})
            users[local] = email
        tok = new_token()
        c.execute(text("INSERT INTO worker (organization_id, name, token_hash, capabilities) VALUES (:o, :n, :h, :c)"),
                  {"o": oid, "n": f"worker-{tag}", "h": token_hash(tok), "c": list(worker_caps)})
    return {"org_id": str(oid), "users": users, "worker_token": tok, "worker_name": f"worker-{tag}"}


def login(app, email) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 204, r.text
    return c


def worker_client(app, token) -> TestClient:
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"


def pdf_bytes(tag: str = "") -> bytes:
    return PDF.replace(b"%%EOF", f"%{tag}\n%%EOF".encode())


@pytest.fixture
def org_a(owner):
    return make_org(owner, {"desk": ["bid_desk"], "viewer": ["viewer"], "manager": ["manager"]})


@pytest.fixture
def org_b(owner):
    return make_org(owner, {"desk": ["bid_desk"]})
