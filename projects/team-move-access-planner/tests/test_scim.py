import httpx
import pytest

from teammove import main

ERROR = "urn:ietf:params:scim:api:messages:2.0:Error"
PATCH = "urn:ietf:params:scim:api:messages:2.0:PatchOp"


@pytest.fixture
def payments(visitor):
    visitor.get("/api/plan", params={"person": "dana"})
    base = main.tools.base_url("payments", visitor.cookies["sid"])
    with httpx.Client(base_url=base) as client:
        yield client


def find(client, name):
    found = client.get("/Users", params={"filter": f'userName eq "{name}"'}).json()
    assert found["schemas"] == ["urn:ietf:params:scim:api:messages:2.0:ListResponse"]
    return found["Resources"]


def group(client, name):
    return next(g for g in client.get("/Groups").json()["Resources"] if g["displayName"] == name)


def patch(client, path, *operations):
    return client.patch(path, json={"schemas": [PATCH], "Operations": list(operations)})


def test_group_members_are_added_and_removed_with_patch(payments):
    dana = find(payments, "dana.okoro@example.com")[0]
    release = group(payments, "Release a payment")
    add = {"op": "add", "path": "members", "value": [{"value": dana["id"]}]}
    for _ in range(2):
        assert patch(payments, f"/Groups/{release['id']}", add).status_code == 204
    members = [m["value"] for m in group(payments, "Release a payment")["members"]]
    assert members.count(dana["id"]) == 1
    remove = {"op": "remove", "path": f'members[value eq "{dana["id"]}"]'}
    assert patch(payments, f"/Groups/{release['id']}", remove).status_code == 204
    assert dana["id"] not in [m["value"] for m in group(payments, "Release a payment")["members"]]


def test_errors_follow_the_standard_shape(payments):
    taken = payments.post("/Users", json={"schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
                                          "userName": "dana.okoro@example.com"})
    assert taken.status_code == 409 and taken.json()["scimType"] == "uniqueness"
    assert taken.json()["schemas"] == [ERROR] and taken.headers["content-type"] == "application/scim+json"
    assert patch(payments, "/Groups/none", {"op": "remove", "path": "members"}).status_code == 404
    assert payments.get("/Users", params={"filter": "title co x"}).json()["scimType"] == "invalidFilter"


def test_a_failed_patch_changes_nothing(payments):
    dana = find(payments, "dana.okoro@example.com")[0]
    release = group(payments, "Release a payment")
    add = {"op": "add", "path": "members", "value": [{"value": dana["id"]}]}
    bad = {"op": "add", "path": "members", "value": [{"value": "nobody"}]}
    assert patch(payments, f"/Groups/{release['id']}", add, bad).status_code == 400
    assert dana["id"] not in [m["value"] for m in group(payments, "Release a payment")["members"]]


def test_an_unknown_tenant_is_not_found(visitor):
    base = main.tools.base_url("payments", "someone-else")
    assert httpx.get(base + "/Users").status_code == 404
