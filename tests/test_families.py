from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from app.db.session import get_engine

MEMBERS = "/api/v1/family-members"
FAMILIES = "/api/v1/families"
ME = "/api/v1/me"


@pytest.fixture
def mother(client, headers):
    data = {"name": "Meena", "relation": "Mother", "age": 61, "blood_group": "B+", "phone": "111"}
    return client.post(MEMBERS, headers=headers, json=data).json()


def invite(client, headers, member):
    response = client.post(f"{MEMBERS}/{member['id']}/invite", headers=headers)
    assert response.status_code == 200
    return response.json()["code"]


def accept(client, headers, code):
    return client.post("/api/v1/invites/accept", headers=headers, json={"code": code})


@pytest.fixture
def joined(client, headers, other_headers, mother):
    response = accept(client, other_headers, invite(client, headers, mother))
    assert response.status_code == 200
    return response.json()


def test_login_is_required(client):
    assert client.get(FAMILIES).status_code == 401
    assert client.post("/api/v1/invites/accept", json={"code": "x"}).status_code == 401
    assert client.post(f"{MEMBERS}/1/invite").status_code == 401


def test_preview_says_who_will_see_the_details_and_changes_nothing(
    client, headers, other_headers, mother
):
    code = invite(client, headers, mother)
    for _ in range(2):
        response = client.post(
            "/api/v1/invites/preview", headers=other_headers, json={"code": code}
        )
        assert response.json() == {
            "owner_name": "Asha",
            "member_name": "Meena",
            "relation": "Mother",
            "visible_to": ["Asha"],
        }
    assert client.get(FAMILIES, headers=other_headers).json() == []


def test_a_member_sees_the_whole_family(client, headers, other_headers, mother, joined):
    client.patch(ME, headers=headers, json={"blood_group": "O-"})
    client.post(MEMBERS, headers=headers, json={"name": "Asha", "relation": "You"})
    client.post(MEMBERS, headers=headers, json={"name": "Ravi", "relation": "Child", "age": 4})

    [family] = client.get(FAMILIES, headers=other_headers).json()
    assert family["family_member_id"] == mother["id"]
    assert family["owner_name"] == "Asha"
    owner, me, child = family["people"]
    assert (owner["is_owner"], owner["is_me"], owner["blood_group"]) == (True, False, "O-")
    assert (me["name"], me["is_me"], me["has_login"], me["age"]) == ("Meena", True, True, 61)
    assert (child["name"], child["is_me"], child["has_login"]) == ("Ravi", False, False)


def test_joining_fills_only_the_blanks_in_the_profile(client, headers, other_headers, mother):
    client.patch(ME, headers=other_headers, json={"age": 62})
    accept(client, other_headers, invite(client, headers, mother))
    profile = client.get(ME, headers=other_headers).json()
    assert (profile["age"], profile["blood_group"], profile["phone"]) == (62, "B+", "111")


def test_there_is_one_copy_of_the_details(client, headers, other_headers, mother, joined):
    url = f"{MEMBERS}/{mother['id']}"
    client.patch(ME, headers=other_headers, json={"existing_diseases": "Asthma", "age": None})
    for body in (
        client.get(url, headers=headers).json(),
        client.get(MEMBERS, headers=headers).json()[0],
    ):
        assert (body["existing_diseases"], body["age"], body["has_login"]) == ("Asthma", None, True)

    changed = client.patch(url, headers=headers, json={"weight_kg": 58, "name": "Amma"}).json()
    assert (changed["weight_kg"], changed["name"]) == (58, "Amma")
    profile = client.get(ME, headers=other_headers).json()
    assert (profile["weight_kg"], profile["full_name"]) == (58, "Asha")


def test_a_member_cannot_change_the_family(client, headers, other_headers, mother, joined):
    child = client.post(MEMBERS, headers=headers, json={"name": "Ravi", "relation": "Child"}).json()
    for member in (mother, child):
        url = f"{MEMBERS}/{member['id']}"
        assert client.get(url, headers=other_headers).status_code == 404
        assert client.patch(url, headers=other_headers, json={"age": 5}).status_code == 404
        assert client.delete(url, headers=other_headers).status_code == 404
        assert client.post(f"{url}/invite", headers=other_headers).status_code == 404
        assert client.delete(f"{url}/link", headers=other_headers).status_code == 404


def test_the_member_keeps_their_own_list_private(client, headers, other_headers, joined):
    client.post(MEMBERS, headers=other_headers, json={"name": "Friend", "relation": "Other"})
    assert [m["name"] for m in client.get(MEMBERS, headers=headers).json()] == ["Meena"]
    assert client.get(FAMILIES, headers=headers).json() == []


def test_codes_work_once_and_ignore_dashes_and_case(client, headers, other_headers, mother):
    code = invite(client, headers, mother)
    typed = f" {code.lower().replace('-', ' ')} "
    assert accept(client, other_headers, typed).status_code == 200
    client.delete(f"{FAMILIES}/{mother['id']}", headers=other_headers)
    assert accept(client, other_headers, code).status_code == 404


def test_old_expired_and_wrong_codes_fail(client, headers, other_headers, mother):
    old = invite(client, headers, mother)
    new = invite(client, headers, mother)
    assert accept(client, other_headers, old).status_code == 404
    assert accept(client, other_headers, "AAAAA-AAAAA").status_code == 404
    with get_engine().begin() as conn:
        conn.execute(text("update family_invites set expires_at = now() - interval '1 second'"))
    assert accept(client, other_headers, new).status_code == 404


def test_invites_that_make_no_sense_are_refused(client, headers, other_headers, mother):
    me = client.post(MEMBERS, headers=headers, json={"name": "Asha", "relation": "You"}).json()
    assert client.post(f"{MEMBERS}/{me['id']}/invite", headers=headers).status_code == 409
    code = invite(client, headers, mother)
    assert accept(client, headers, code).status_code == 409
    assert accept(client, other_headers, code).status_code == 200
    # Already joined, both as this member and as a second one.
    assert client.post(f"{MEMBERS}/{mother['id']}/invite", headers=headers).status_code == 409
    aunt = client.post(MEMBERS, headers=headers, json={"name": "Uma", "relation": "Other"}).json()
    assert accept(client, other_headers, invite(client, headers, aunt)).status_code == 409


def test_a_code_used_twice_at_once_joins_only_once(client, headers, other_headers, mother):
    code = invite(client, headers, mother)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda _: accept(client, other_headers, code), range(4)))
    assert sorted(r.status_code for r in results) == [200, 404, 404, 404]


@pytest.mark.parametrize("who", ["owner", "member"])
def test_either_side_can_disconnect(client, headers, other_headers, mother, joined, who):
    client.patch(ME, headers=other_headers, json={"age": 70})
    if who == "owner":
        url, by = f"{MEMBERS}/{mother['id']}/link", headers
    else:
        url, by = f"{FAMILIES}/{mother['id']}", other_headers
    assert client.delete(url, headers=by).status_code == 204
    assert client.delete(url, headers=by).status_code == 404

    assert client.get(FAMILIES, headers=other_headers).json() == []
    assert client.get(ME, headers=other_headers).json()["age"] == 70
    assert client.get(f"{MEMBERS}/{mother['id']}", headers=headers).json() == mother


def test_strangers_cannot_leave_for_someone_else(client, headers, mother, joined):
    assert client.delete(f"{FAMILIES}/{mother['id']}", headers=headers).status_code == 404


def test_removing_a_member_ends_their_access(client, headers, other_headers, mother, joined):
    assert client.delete(f"{MEMBERS}/{mother['id']}", headers=headers).status_code == 204
    assert client.get(FAMILIES, headers=other_headers).json() == []
    assert client.get(ME, headers=other_headers).json()["age"] == 61


def test_someone_with_a_login_cannot_become_you(client, headers, other_headers, mother):
    url = f"{MEMBERS}/{mother['id']}"
    code = invite(client, headers, mother)
    client.patch(url, headers=headers, json={"relation": "You"})
    assert accept(client, other_headers, code).status_code == 404

    aunt = client.post(MEMBERS, headers=headers, json={"name": "Uma", "relation": "Other"}).json()
    accept(client, other_headers, invite(client, headers, aunt))
    response = client.patch(f"{MEMBERS}/{aunt['id']}", headers=headers, json={"relation": "You"})
    assert response.status_code == 409


def test_an_owner_without_a_profile_can_invite(client, headers, other_headers, user_id, mother):
    """Users who signed up before the database trigger existed have no profile."""
    with get_engine().begin() as conn:
        conn.execute(text("delete from profiles where id = :id"), {"id": user_id})
    response = accept(client, other_headers, invite(client, headers, mother))
    assert response.status_code == 200
    assert response.json()["owner_name"] == "asha"


def test_two_codes_from_one_family_used_at_once(client, headers, other_headers):
    codes = []
    for name in ["A", "B", "C", "D"]:
        data = {"name": name, "relation": "Other"}
        member = client.post(MEMBERS, headers=headers, json=data).json()
        codes.append(invite(client, headers, member))
    with ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda code: accept(client, other_headers, code), codes))
    assert sorted(response.status_code for response in results) == [200, 409, 409, 409]
