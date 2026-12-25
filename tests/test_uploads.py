import pytest

URL = "/api/v1/uploads"
MEMBERS_URL = "/api/v1/family-members"


@pytest.fixture
def member(client, headers):
    data = {"name": "Meena", "relation": "Mother"}
    return client.post(MEMBERS_URL, headers=headers, json=data).json()


@pytest.fixture
def file_details(user_id):
    return {
        "storage_path": f"{user_id}/blood-test.pdf",
        "file_name": "blood-test.pdf",
        "size_bytes": 1024,
        "kind": "Lab Document",
        "mime_type": "application/pdf",
    }


@pytest.fixture
def upload(client, headers, file_details, member):
    data = {**file_details, "family_member_id": member["id"]}
    response = client.post(URL, headers=headers, json=data)
    assert response.status_code == 201
    return response.json()


def test_login_is_required(client):
    assert client.get(URL).status_code == 401


def test_create_read_and_list(client, headers, user_id, upload):
    assert upload["user_id"] == str(user_id)
    assert upload["member_name"] == "Meena"
    assert upload["storage_bucket"] == "medical-uploads"
    assert client.get(f"{URL}/{upload['id']}", headers=headers).json() == upload
    assert client.get(URL, headers=headers).json() == [upload]


def test_list_is_newest_first_with_filter_and_pages(client, headers, user_id, file_details, upload):
    second = {**file_details, "storage_path": f"{user_id}/scans/xray.png"}
    newest = client.post(URL, headers=headers, json=second).json()
    assert newest["member_name"] == "Family"

    def ids(**params):
        return [row["id"] for row in client.get(URL, headers=headers, params=params).json()]

    assert ids() == [newest["id"], upload["id"]]
    assert ids(family_member_id=upload["family_member_id"]) == [upload["id"]]
    assert ids(limit=1, offset=1) == [upload["id"]]


def test_update(client, headers, upload):
    url = f"{URL}/{upload['id']}"
    body = client.patch(url, headers=headers, json={"file_name": "March.pdf"}).json()
    assert body["file_name"] == "March.pdf"
    assert body["member_name"] == "Meena"
    body = client.patch(url, headers=headers, json={"family_member_id": None}).json()
    assert body["family_member_id"] is None
    assert body["member_name"] == "Family"


def test_delete(client, headers, upload):
    url = f"{URL}/{upload['id']}"
    assert client.delete(url, headers=headers).status_code == 204
    assert client.get(url, headers=headers).status_code == 404


def test_deleting_a_member_keeps_their_uploads(client, headers, member, upload):
    client.delete(f"{MEMBERS_URL}/{member['id']}", headers=headers)
    body = client.get(f"{URL}/{upload['id']}", headers=headers).json()
    assert body["family_member_id"] is None
    assert body["member_name"] == "Meena"


def test_other_users_cannot_reach_it(client, headers, other_headers, upload):
    url = f"{URL}/{upload['id']}"
    assert client.get(URL, headers=other_headers).json() == []
    assert client.get(url, headers=other_headers).status_code == 404
    assert client.patch(url, headers=other_headers, json={"kind": "File"}).status_code == 404
    assert client.delete(url, headers=other_headers).status_code == 404
    assert client.get(url, headers=headers).json() == upload


def test_cannot_link_to_someone_elses_member(
    client, headers, other_headers, other_user_id, file_details, upload
):
    stranger = client.post(
        MEMBERS_URL, headers=other_headers, json={"name": "Ravi", "relation": "Father"}
    ).json()
    data = {**file_details, "storage_path": file_details["storage_path"] + "2"}
    data["family_member_id"] = stranger["id"]
    assert client.post(URL, headers=headers, json=data).status_code == 404
    link = {"family_member_id": stranger["id"]}
    response = client.patch(f"{URL}/{upload['id']}", headers=headers, json=link)
    assert response.status_code == 404


def test_same_file_cannot_be_saved_twice(client, headers, file_details, upload):
    assert client.post(URL, headers=headers, json=file_details).status_code == 409


def test_file_must_be_in_your_own_folder(client, headers, user_id, other_user_id, file_details):
    for path in [f"{other_user_id}/a.pdf", f"{user_id}/../{other_user_id}/a.pdf", str(user_id)]:
        data = {**file_details, "storage_path": path}
        assert client.post(URL, headers=headers, json=data).status_code == 422


@pytest.mark.parametrize(
    "change",
    [{"file_name": " "}, {"kind": "Video"}, {"size_bytes": -1}, {"mime_type": "text/html"}],
)
def test_invalid_uploads_are_rejected(client, headers, file_details, change):
    data = {**file_details, **change}
    assert client.post(URL, headers=headers, json=data).status_code == 422
