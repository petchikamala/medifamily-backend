"""Test setup. Tests use a throwaway local Postgres, never your Supabase database."""

import os
import time
import uuid
from types import SimpleNamespace

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/postgres"
)
SUPABASE_URL = "https://test-project.supabase.co"
# Set before importing the app. These win over anything in .env.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["SUPABASE_URL"] = SUPABASE_URL

import jwt  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.core import security  # noqa: E402
from app.db.session import get_engine  # noqa: E402
from app.main import app  # noqa: E402

SUPABASE_STAND_IN = """
drop schema if exists auth cascade;
drop schema public cascade;
create schema public;
create schema auth;
create table auth.users (id uuid primary key, email text, raw_user_meta_data jsonb);
create function auth.uid() returns uuid language sql as 'select null::uuid';
do $$ begin
  create role anon;
  create role authenticated;
exception when duplicate_object then null;
end $$;
"""

SIGNING_KEY = ec.generate_private_key(ec.SECP256R1())


@pytest.fixture(scope="session")
def database():
    if make_url(TEST_DATABASE_URL).host not in ("localhost", "127.0.0.1"):
        pytest.exit("TEST_DATABASE_URL must be local, because the tests delete data")
    with get_engine().begin() as conn:
        # Start clean, then add small stand-ins for what Supabase provides.
        conn.execute(text(SUPABASE_STAND_IN))
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def client(monkeypatch):
    fake_jwks = SimpleNamespace(
        get_signing_key_from_jwt=lambda token: SimpleNamespace(key=SIGNING_KEY.public_key())
    )
    monkeypatch.setattr(security, "get_jwks_client", lambda: fake_jwks)
    return TestClient(app)


def add_user():
    new_id = uuid.uuid4()
    with get_engine().begin() as conn:
        conn.execute(
            text(
                "insert into auth.users (id, email, raw_user_meta_data) "
                """values (:id, 'asha@example.com', '{"full_name": "Asha"}')"""
            ),
            {"id": new_id},
        )
    return new_id


def delete_user(user_id):
    with get_engine().begin() as conn:
        conn.execute(text("delete from auth.users where id = :id"), {"id": user_id})


@pytest.fixture
def user_id(database):
    new_id = add_user()
    yield new_id
    delete_user(new_id)


@pytest.fixture
def other_user_id(database):
    new_id = add_user()
    yield new_id
    delete_user(new_id)


@pytest.fixture
def make_headers():
    """Builds a login header like the one the app sends. Pass claims to override them."""

    def build(user_id, key=SIGNING_KEY, **claims):
        payload = {
            "sub": str(user_id),
            "email": "asha@example.com",
            "aud": "authenticated",
            "iss": f"{SUPABASE_URL}/auth/v1",
            "exp": int(time.time()) + 3600,
            **claims,
        }
        return {"Authorization": f"Bearer {jwt.encode(payload, key, algorithm='ES256')}"}

    return build


@pytest.fixture
def headers(make_headers, user_id):
    return make_headers(user_id)


@pytest.fixture
def other_headers(make_headers, other_user_id):
    return make_headers(other_user_id)
