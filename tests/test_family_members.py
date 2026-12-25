import pytest

URL = "/api/v1/family-members"


@pytest.fixture
def mother(client, headers):
    data = {"name": "Meena", "relation": "Mother", "age": 61, "blood_group": "B+"}
    response = client.post(URL, headers=headers, json=data)
    assert response.status_code == 201
    return response.json()


def test_login_is_required(client):
    assert client.get(URL).status_code == 401


def test_create_read_and_list(client, headers, user_id, mother):
    assert mother["user_id"] == str(user_id)
    assert mother["age"] == 61
    assert mother["existing_diseases"] == ""
    assert client.get(f"{URL}/{mother['id']}", headers=headers).json() == mother
    assert client.get(URL, headers=headers).json() == [mother]


def test_update_changes_only_the_sent_fields(client, headers, mother):
    url = f"{URL}/{mother['id']}"
    response = client.patch(url, headers=headers, json={"existing_diseases": "Asthma"})
    assert response.status_code == 200
    body = client.get(url, headers=headers).json()
    assert body["existing_diseases"] == "Asthma"
    assert body["name"] == "Meena"
    assert body["age"] == 61


def test_delete(client, headers, mother):
    url = f"{URL}/{mother['id']}"
    assert client.delete(url, headers=headers).status_code == 204
    assert client.get(url, headers=headers).status_code == 404


def test_other_users_cannot_reach_it(client, headers, other_headers, mother):
    url = f"{URL}/{mother['id']}"
    assert client.get(URL, headers=other_headers).json() == []
    assert client.get(url, headers=other_headers).status_code == 404
    assert client.patch(url, headers=other_headers, json={"name": "X"}).status_code == 404
    assert client.delete(url, headers=other_headers).status_code == 404
    assert client.get(url, headers=headers).json() == mother


def test_your_own_row_is_protected(client, headers, mother):
    me = client.post(URL, headers=headers, json={"name": "Asha", "relation": "You"}).json()
    url = f"{URL}/{me['id']}"
    second = client.post(URL, headers=headers, json={"name": "Asha 2", "relation": "You"})
    assert second.status_code == 409
    promote = client.patch(f"{URL}/{mother['id']}", headers=headers, json={"relation": "You"})
    assert promote.status_code == 409
    assert client.patch(url, headers=headers, json={"relation": "Other"}).status_code == 409
    assert client.delete(url, headers=headers).status_code == 409
    assert client.patch(url, headers=headers, json={"name": "Asha K"}).status_code == 200


@pytest.mark.parametrize(
    "data",
    [
        {"name": "Meena"},
        {"name": " ", "relation": "Mother"},
        {"name": "Meena", "relation": "Aunt"},
        {"name": "Meena", "relation": "Mother", "age": 130},
        {"name": "Meena", "relation": "Mother", "user_id": "x"},
        {"name": "Meena", "relation": "Mother", "photo_path": "someone-else/photo.jpg"},
    ],
)
def test_invalid_members_are_rejected(client, headers, data):
    assert client.post(URL, headers=headers, json=data).status_code == 422


@pytest.mark.parametrize("member_id", ["0", "abc", str(2**63)])
def test_invalid_ids_are_rejected(client, headers, member_id):
    assert client.get(f"{URL}/{member_id}", headers=headers).status_code == 422
