import uuid

import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import text

from app.db.session import get_engine

URL = "/api/v1/me"


def test_login_is_required(client):
    assert client.get(URL).status_code == 401


@pytest.mark.parametrize(
    "claims",
    [
        {"exp": 1},
        {"aud": "someone-else"},
        {"iss": "https://other-project.supabase.co/auth/v1"},
        {"sub": "not-a-uuid"},
        {"key": ec.generate_private_key(ec.SECP256R1())},
    ],
    ids=["expired", "wrong audience", "wrong issuer", "bad user id", "wrong signature"],
)
def test_bad_tokens_are_rejected(client, make_headers, claims):
    headers = make_headers(uuid.uuid4(), **claims)
    assert client.get(URL, headers=headers).status_code == 401


def test_first_request_creates_a_profile(client, make_headers, user_id):
    response = client.get(URL, headers=make_headers(user_id))
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(user_id)
    assert body["email"] == "asha@example.com"
    assert body["name"] is None
    assert body["reminders_enabled"] is False


def test_update_changes_only_the_sent_fields(client, make_headers, user_id):
    headers = make_headers(user_id)
    client.patch(URL, headers=headers, json={"name": "Asha", "reminders_enabled": True})
    client.patch(URL, headers=headers, json={"phone": "+919800000000"})
    body = client.get(URL, headers=headers).json()
    assert body["name"] == "Asha"
    assert body["phone"] == "+919800000000"
    assert body["reminders_enabled"] is True


@pytest.mark.parametrize("change", [{"reminders_enabled": None}, {"id": "x"}, {"name": ""}])
def test_invalid_updates_are_rejected(client, make_headers, user_id, change):
    response = client.patch(URL, headers=make_headers(user_id), json=change)
    assert response.status_code == 422


def test_every_table_has_row_level_security(database):
    query = text(
        "select relname from pg_class where relnamespace = 'public'::regnamespace "
        "and relkind = 'r' and not relrowsecurity"
    )
    with get_engine().connect() as conn:
        assert conn.scalars(query).all() == []


def test_models_match_migrations(database):
    command.check(Config("alembic.ini"))
