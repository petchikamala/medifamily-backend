import json

import httpx2
import pytest
from sqlalchemy import text

from app.db.session import get_engine
from app.services import push
from tests.conftest import add_user, delete_user

SOS = "/api/v1/sos"
MEMBERS = "/api/v1/family-members"
ME = "/api/v1/me"


class FakeExpo:
    """Stands in for Expo's server, so that tests never send real notifications."""

    def __init__(self):
        self.requests = []
        self.failures = []  # Answers to give first, before working normally
        self.bad_tokens = {}  # Token -> Expo's error code
        self.other_app = set()  # Tokens that make Expo refuse the whole request

    def answer(self, request):
        messages = json.loads(request.content)
        self.requests.append(messages)
        if self.failures:
            failure = self.failures.pop(0)
            if isinstance(failure, Exception):
                raise failure
            return failure
        if len(messages) > 1 and self.other_app & {m["to"] for m in messages}:
            error = {"code": "PUSH_TOO_MANY_EXPERIENCE_IDS"}
            return httpx2.Response(400, json={"errors": [error]})
        return httpx2.Response(200, json={"data": [self.ticket(m["to"]) for m in messages]})

    def ticket(self, token):
        if error := self.bad_tokens.get(token):
            return {"status": "error", "message": "no", "details": {"error": error}}
        return {"status": "ok", "id": "ticket"}

    @property
    def sent_to(self):
        return sorted(m["to"] for messages in self.requests for m in messages)


@pytest.fixture(autouse=True)
def expo(monkeypatch):
    fake = FakeExpo()
    real_client = httpx2.Client
    monkeypatch.setattr(
        push.httpx2,
        "Client",
        lambda **options: real_client(transport=httpx2.MockTransport(fake.answer), **options),
    )
    monkeypatch.setattr(push.time, "sleep", lambda seconds: None)
    return fake


@pytest.fixture
def third_headers(database, make_headers):
    new_id = add_user()
    yield make_headers(new_id)
    delete_user(new_id)


def token(name):
    return f"ExponentPushToken[{name}]"


def add_phone(client, headers, name):
    body = {"expo_push_token": token(name), "platform": "android"}
    assert client.post("/api/v1/devices", headers=headers, json=body).status_code == 200


def join(client, owner, member, name="Meena", relation="Mother"):
    data = {"name": name, "relation": relation}
    member_id = client.post(MEMBERS, headers=owner, json=data).json()["id"]
    code = client.post(f"{MEMBERS}/{member_id}/invite", headers=owner).json()["code"]
    response = client.post("/api/v1/invites/accept", headers=member, json={"code": code})
    assert response.status_code == 200


def send(client, headers, **body):
    response = client.post(SOS, headers=headers, json=body)
    assert response.status_code == 201
    return response.json()


def test_login_is_required(client):
    assert client.post(SOS, json={}).status_code == 401
    assert client.get(SOS).status_code == 401
    assert client.post(f"{SOS}/1/resolve").status_code == 401


def test_the_owner_alerts_the_members(client, headers, other_headers, expo):
    client.patch(ME, headers=other_headers, json={"full_name": "Meena"})
    join(client, headers, other_headers)
    add_phone(client, headers, "mine")
    add_phone(client, other_headers, "phone")
    add_phone(client, other_headers, "tablet")
    client.patch(
        ME,
        headers=headers,
        json={"phone": "98765", "blood_group": "B+", "existing_diseases": "Asthma"},
    )

    alert = send(client, headers, note="I fell down")
    assert (alert["direction"], alert["status"]) == ("outgoing", "active")
    assert alert["recipients"] == [{"name": "Meena", "phones_alerted": 2}]
    message = (
        "MEDIFAMILY SOS ALERT from Asha: I fell down Blood Group: B+ Conditions: Asthma "
        "Please call back immediately."
    )
    assert alert["message"] == message

    assert expo.sent_to == [token("phone"), token("tablet")]
    first = expo.requests[0][0]
    assert first["title"] == "🚨 SOS Alert from Asha"
    assert (first["body"], first["priority"]) == (message, "high")
    assert first["channelId"] == "medifamily_sos_emergency"
    assert first["data"]["timestamp"] > 1_700_000_000_000
    assert {**first["data"], "timestamp": 0} == {
        "type": "medifamily_sos",
        "direction": "incoming",
        "eventId": str(alert["id"]),
        "memberName": "Asha",
        "relation": "Other",
        "phone": "98765",
        "bloodGroup": "B+",
        "existingDiseases": "Asthma",
        "message": message,
        "timestamp": 0,
    }


def test_a_member_alerts_the_owner_and_other_members(
    client, headers, other_headers, third_headers, expo
):
    join(client, headers, other_headers)
    join(client, headers, third_headers, "Ravi", "Sibling")
    for who, name in ((headers, "owner"), (other_headers, "me"), (third_headers, "sibling")):
        add_phone(client, who, name)
    send(client, other_headers)
    relations = {m["to"]: m["data"]["relation"] for m in expo.requests[0]}
    assert relations == {token("owner"): "Mother", token("sibling"): "Other"}


def test_people_in_two_families_get_one_alert(client, headers, other_headers, expo):
    join(client, headers, other_headers)
    join(client, other_headers, headers, "Asha", "Child")
    add_phone(client, other_headers, "phone")
    send(client, headers)
    assert expo.sent_to == [token("phone")]
    assert expo.requests[0][0]["data"]["relation"] == "Child"


def test_strangers_are_not_alerted_and_see_nothing(client, headers, other_headers, expo):
    client.post(MEMBERS, headers=headers, json={"name": "Meena", "relation": "Mother"})
    add_phone(client, other_headers, "stranger")
    alert = send(client, headers)
    assert alert["recipients"] == []
    assert expo.requests == []
    assert client.get(SOS, headers=other_headers).json() == []
    assert client.post(f"{SOS}/{alert['id']}/resolve", headers=other_headers).status_code == 404
    assert client.get(SOS, headers=headers).json() == [alert]


def test_families_of_the_same_person_do_not_see_each_other(
    client, headers, other_headers, third_headers
):
    # Two owners who don't know each other, with one member in common.
    join(client, headers, other_headers)
    join(client, third_headers, other_headers)
    assert len(send(client, other_headers)["recipients"]) == 2
    for owner in (headers, third_headers):
        [alert] = client.get(SOS, headers=owner).json()
        assert alert["recipients"] is None
    send(client, headers)
    assert len(client.get(SOS, headers=third_headers).json()) == 1


def test_people_who_left_are_not_alerted(client, headers, other_headers, expo):
    join(client, headers, other_headers)
    add_phone(client, other_headers, "phone")
    [family] = client.get("/api/v1/families", headers=other_headers).json()
    client.delete(f"/api/v1/families/{family['family_member_id']}", headers=other_headers)
    assert send(client, headers)["recipients"] == []
    assert expo.requests == []


def test_history_and_resolving(client, headers, other_headers):
    join(client, headers, other_headers)
    first, second = send(client, headers), send(client, other_headers)
    history = client.get(SOS, headers=headers).json()
    assert [(a["id"], a["direction"]) for a in history] == [
        (second["id"], "incoming"),
        (first["id"], "outgoing"),
    ]
    assert history[0]["sender_relation"] == "Mother"

    url = f"{SOS}/{first['id']}/resolve"
    resolved = client.post(url, headers=other_headers).json()
    assert resolved["status"] == "resolved"
    again = client.post(url, headers=headers).json()
    assert again["resolved_at"] == resolved["resolved_at"]
    statuses = [a["status"] for a in client.get(SOS, headers=headers).json()]
    assert statuses == ["active", "resolved"]


def test_phones_that_are_gone_are_removed(client, headers, other_headers, expo):
    join(client, headers, other_headers)
    for name in ("old", "new", "odd"):
        add_phone(client, other_headers, name)
    expo.bad_tokens = {token("old"): "DeviceNotRegistered", token("odd"): "MessageTooBig"}
    assert send(client, headers)["recipients"][0]["phones_alerted"] == 1
    with get_engine().connect() as conn:
        left = conn.scalars(text("select expo_push_token from devices")).all()
    assert sorted(left) == [token("new"), token("odd")]


def test_one_token_from_another_app_does_not_block_the_rest(client, headers, other_headers, expo):
    join(client, headers, other_headers)
    add_phone(client, other_headers, "good")
    add_phone(client, other_headers, "foreign")
    expo.other_app = {token("foreign")}
    assert send(client, headers)["recipients"][0]["phones_alerted"] == 2


@pytest.mark.parametrize(
    "failure", [httpx2.ConnectError("down"), httpx2.Response(503), httpx2.Response(429)]
)
def test_it_tries_again_and_never_fails(client, headers, other_headers, expo, failure):
    join(client, headers, other_headers)
    add_phone(client, other_headers, "phone")
    expo.failures = [failure]
    assert send(client, headers)["recipients"][0]["phones_alerted"] == 1

    expo.failures = [failure, failure]
    assert send(client, headers)["recipients"][0]["phones_alerted"] == 0
    assert len(client.get(SOS, headers=headers).json()) == 2


def test_an_unexpected_answer_counts_as_not_sent(client, headers, other_headers, expo):
    join(client, headers, other_headers)
    add_phone(client, other_headers, "phone")
    expo.failures = [httpx2.Response(200, text="hello")]
    assert send(client, headers)["recipients"][0]["phones_alerted"] == 0


def test_long_tamil_text_fits_in_a_notification(client, headers, other_headers, expo):
    join(client, headers, other_headers)
    add_phone(client, other_headers, "phone")
    client.patch(
        ME, headers=headers, json={"full_name": "அ" * 100, "existing_diseases": "அ" * 2000}
    )
    send(client, headers, note="அ" * 300)
    size = len(json.dumps(expo.requests[0][0], ensure_ascii=False).encode())
    assert size < 4096


@pytest.mark.parametrize("body", [{"note": "a" * 301}, {"note": None}, {"extra": 1}])
def test_invalid_requests_are_refused(client, headers, body):
    assert client.post(SOS, headers=headers, json=body).status_code == 422
