import uuid

import pytest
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


def test_signup_creates_a_profile(client, make_headers, user_id):
    response = client.get(URL, headers=make_headers(user_id))
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(user_id)
    assert body["email"] == "asha@example.com"
    assert body["full_name"] == "Asha"
    assert body["reminders_enabled"] is True
    assert body["tour_completed"] is False


@pytest.mark.parametrize(
    ("details", "name", "photo"),
    [
        ({"full_name": " Asha K "}, "Asha K", None),
        (
            {"name": "Asha G", "picture": "https://example.com/a.jpg"},
            "Asha G",
            "https://example.com/a.jpg",
        ),
        ({}, "asha", None),
    ],
    ids=["email signup", "Google login", "no name"],
)
def test_missing_profile_is_filled_in_from_the_login(
    client, make_headers, user_id, details, name, photo
):
    """Users who signed up before the database trigger existed have no profile."""
    with get_engine().begin() as conn:
        conn.execute(text("delete from profiles where id = :id"), {"id": user_id})
    response = client.get(URL, headers=make_headers(user_id, user_metadata=details))
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "asha@example.com"
    assert body["full_name"] == name
    assert body["photo_path"] == photo


def test_update_changes_only_the_sent_fields(client, make_headers, user_id):
    headers = make_headers(user_id)
    before = client.get(URL, headers=headers).json()
    client.patch(URL, headers=headers, json={"weight_kg": 62.5, "blood_group": "O+"})
    response = client.patch(URL, headers=headers, json={"phone": "+919800000000"})
    assert response.status_code == 200
    body = client.get(URL, headers=headers).json()
    assert body["full_name"] == "Asha"
    assert body["weight_kg"] == 62.5
    assert body["blood_group"] == "O+"
    assert body["phone"] == "+919800000000"
    assert body["updated_at"] > before["updated_at"]


def test_optional_fields_can_be_cleared(client, make_headers, user_id):
    headers = make_headers(user_id)
    client.patch(URL, headers=headers, json={"age": 40})
    assert client.patch(URL, headers=headers, json={"age": None}).json()["age"] is None


@pytest.mark.parametrize(
    "change",
    [
        {"reminders_enabled": None},
        {"id": "x"},
        {"full_name": "  "},
        {"age": 0},
        {"age": 0.04},
        {"height_cm": 500},
        {"weight_kg": 1},
        {"blood_group": "C+"},
    ],
)
def test_invalid_updates_are_rejected(client, make_headers, user_id, change):
    response = client.patch(URL, headers=make_headers(user_id), json=change)
    assert response.status_code == 422


def test_photo_must_be_in_your_own_folder(client, headers, user_id, other_user_id):
    path = f"{user_id}/me.jpg"
    assert client.patch(URL, headers=headers, json={"photo_path": path}).status_code == 200
    path = f"{other_user_id}/me.jpg"
    assert client.patch(URL, headers=headers, json={"photo_path": path}).status_code == 422


@pytest.mark.parametrize(
    "body",
    [r'{"full_name": "a\u0000b"}', r'{"phone": "\ud800"}', '{"age": NaN}', '{"phone": ', "[]"],
    ids=["null character", "broken character", "not a number", "cut-off JSON", "not an object"],
)
def test_malformed_input_gets_a_clear_error(client, headers, body):
    headers = {**headers, "Content-Type": "application/json"}
    response = client.patch(URL, headers=headers, content=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/me", None),
        ("POST", "/family-members", {"name": "Meena", "relation": "Mother"}),
        ("POST", "/devices", {"expo_push_token": "ExponentPushToken[gone]", "platform": "ios"}),
        ("POST", "/sos", {}),
    ],
)
def test_a_deleted_account_is_refused(client, make_headers, database, method, path, body):
    """The login token of a deleted user still works until it expires."""
    headers = make_headers(uuid.uuid4())
    response = client.request(method, f"/api/v1{path}", headers=headers, json=body)
    assert response.status_code == 401
