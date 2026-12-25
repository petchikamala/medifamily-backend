import pytest
from sqlalchemy import text

from app.db.session import get_engine

URL = "/api/v1/devices"
TOKEN = "ExponentPushToken[abc-123_XYZ]"
PHONE = {"expo_push_token": TOKEN, "platform": "android"}


def owners():
    with get_engine().connect() as conn:
        query = text("select user_id from devices where expo_push_token = :token")
        return conn.scalars(query, {"token": TOKEN}).all()


def test_login_is_required(client):
    assert client.post(URL, json=PHONE).status_code == 401
    assert client.post(f"{URL}/remove", json={"expo_push_token": TOKEN}).status_code == 401


def test_saving_twice_keeps_one_row(client, headers, user_id):
    first = client.post(URL, headers=headers, json=PHONE)
    second = client.post(URL, headers=headers, json=PHONE)
    assert first.status_code == second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert second.json()["last_seen_at"] > first.json()["last_seen_at"]
    assert owners() == [user_id]


def test_a_phone_belongs_to_the_last_login(client, headers, other_headers, other_user_id):
    client.post(URL, headers=headers, json=PHONE)
    client.post(URL, headers=other_headers, json=PHONE)
    assert owners() == [other_user_id]


def test_only_its_user_can_remove_it(client, headers, other_headers, user_id):
    client.post(URL, headers=headers, json=PHONE)
    body = {"expo_push_token": TOKEN}
    assert client.post(f"{URL}/remove", headers=other_headers, json=body).status_code == 204
    assert owners() == [user_id]
    assert client.post(f"{URL}/remove", headers=headers, json=body).status_code == 204
    assert owners() == []


@pytest.mark.parametrize(
    "change", [{"expo_push_token": "abc"}, {"platform": "web"}, {"user_id": "x"}]
)
def test_invalid_devices_are_rejected(client, headers, change):
    assert client.post(URL, headers=headers, json={**PHONE, **change}).status_code == 422
