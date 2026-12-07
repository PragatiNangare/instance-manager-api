import pytest

from tests.conftest import VALID_INSTANCE


def create(client, headers, **overrides):
    return client.post("/instances", json={**VALID_INSTANCE, **overrides}, headers=headers)


def test_create_instance(client, auth_headers):
    r = create(client, auth_headers)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "running"
    assert body["image"] == "ubuntu-22.04"
    assert body["label"] == "web-server-1"


@pytest.mark.parametrize(
    "overrides",
    [
        {"region": "mars-1"},
        {"plan": "gigantic"},
        {"label": "ab"},
        {"label": "bad label!"},
        {"label": "-starts-with-dash"},
    ],
)
def test_create_validation(client, auth_headers, overrides):
    assert create(client, auth_headers, **overrides).status_code == 422


def test_duplicate_label_per_owner(client, auth_headers, other_headers):
    assert create(client, auth_headers).status_code == 201
    assert create(client, auth_headers).status_code == 409
    # a different user may reuse the label
    assert create(client, other_headers).status_code == 201


def test_get_instance(client, auth_headers):
    iid = create(client, auth_headers).json()["id"]
    r = client.get(f"/instances/{iid}", headers=auth_headers)
    assert r.status_code == 200 and r.json()["id"] == iid


def test_get_missing_instance(client, auth_headers):
    assert client.get("/instances/12345", headers=auth_headers).status_code == 404


def test_cannot_access_other_users_instance(client, auth_headers, other_headers):
    iid = create(client, auth_headers).json()["id"]
    assert client.get(f"/instances/{iid}", headers=other_headers).status_code == 404
    assert client.patch(f"/instances/{iid}", json={"label": "stolen"}, headers=other_headers).status_code == 404
    assert client.delete(f"/instances/{iid}", headers=other_headers).status_code == 404
    assert client.post(f"/instances/{iid}/shutdown", headers=other_headers).status_code == 404


def test_list_only_returns_own_instances(client, auth_headers, other_headers):
    create(client, auth_headers, label="mine-1")
    create(client, other_headers, label="theirs-1")
    r = client.get("/instances", headers=auth_headers)
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["label"] == "mine-1"


def test_admin_sees_all_and_can_access_any(client, auth_headers, other_headers, admin_headers):
    iid = create(client, auth_headers, label="mine-1").json()["id"]
    create(client, other_headers, label="theirs-1")
    assert client.get("/instances", headers=admin_headers).json()["total"] == 2
    assert client.get(f"/instances/{iid}", headers=admin_headers).status_code == 200


def test_pagination(client, auth_headers):
    for i in range(5):
        create(client, auth_headers, label=f"server-{i}")
    page1 = client.get("/instances?page=1&page_size=2", headers=auth_headers).json()
    page3 = client.get("/instances?page=3&page_size=2", headers=auth_headers).json()
    assert page1["total"] == 5 and len(page1["items"]) == 2
    assert len(page3["items"]) == 1
    assert client.get("/instances?page=0", headers=auth_headers).status_code == 422
    assert client.get("/instances?page_size=1000", headers=auth_headers).status_code == 422


def test_filters(client, auth_headers):
    create(client, auth_headers, label="a-server", region="us-east")
    iid = create(client, auth_headers, label="b-server", region="eu-west").json()["id"]
    client.post(f"/instances/{iid}/shutdown", headers=auth_headers)

    assert client.get("/instances?region=eu-west", headers=auth_headers).json()["total"] == 1
    assert client.get("/instances?status=offline", headers=auth_headers).json()["total"] == 1
    assert client.get("/instances?status=running&region=eu-west", headers=auth_headers).json()["total"] == 0
    assert client.get("/instances?region=mars", headers=auth_headers).status_code == 422


def test_rename(client, auth_headers):
    iid = create(client, auth_headers).json()["id"]
    r = client.patch(f"/instances/{iid}", json={"label": "renamed-1"}, headers=auth_headers)
    assert r.status_code == 200 and r.json()["label"] == "renamed-1"


def test_rename_conflict(client, auth_headers):
    create(client, auth_headers, label="first-1")
    iid = create(client, auth_headers, label="second-1").json()["id"]
    r = client.patch(f"/instances/{iid}", json={"label": "first-1"}, headers=auth_headers)
    assert r.status_code == 409


def test_delete(client, auth_headers):
    iid = create(client, auth_headers).json()["id"]
    assert client.delete(f"/instances/{iid}", headers=auth_headers).status_code == 204
    assert client.get(f"/instances/{iid}", headers=auth_headers).status_code == 404


def test_power_state_machine(client, auth_headers):
    iid = create(client, auth_headers).json()["id"]
    assert client.post(f"/instances/{iid}/boot", headers=auth_headers).status_code == 409  # already running
    assert client.post(f"/instances/{iid}/reboot", headers=auth_headers).json()["status"] == "running"
    assert client.post(f"/instances/{iid}/shutdown", headers=auth_headers).json()["status"] == "offline"
    assert client.post(f"/instances/{iid}/shutdown", headers=auth_headers).status_code == 409
    assert client.post(f"/instances/{iid}/reboot", headers=auth_headers).status_code == 409
    assert client.post(f"/instances/{iid}/boot", headers=auth_headers).json()["status"] == "running"


def test_unknown_action(client, auth_headers):
    iid = create(client, auth_headers).json()["id"]
    assert client.post(f"/instances/{iid}/explode", headers=auth_headers).status_code == 404
