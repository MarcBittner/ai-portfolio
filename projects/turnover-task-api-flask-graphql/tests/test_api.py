import pytest

from turnover_api import triage
from turnover_api.app import create_app


def _caller(reply):
    def call(text, visitor=""):
        if isinstance(reply, Exception):
            raise reply
        return reply, "model (test)"
    return call


@pytest.fixture
def client():
    return create_app(triage_caller=_caller('{"type": "maintenance", "priority": "urgent", "title": "Hot tub heater"}')).test_client()


def gql(client, query, variables=None):
    r = client.post("/graphql", json={"query": query, "variables": variables})
    return r, r.get_json()


def test_health_and_seed(client):
    assert client.get("/health").get_json() == {"status": "ok"}
    s = client.get("/api/summary").get_json()
    assert s["properties"] == 6 and sum(s["by_status"].values()) == 30


def test_rest_filter_and_pagination(client):
    open_tasks = client.get("/api/tasks?status=open&limit=100").get_json()
    assert open_tasks and all(t["status"] == "open" for t in open_tasks)
    page = client.get("/api/tasks?limit=5&offset=5").get_json()
    assert [t["id"] for t in page] == [6, 7, 8, 9, 10]


def test_rest_list_is_one_statement_regardless_of_size(client):
    r = client.get("/api/tasks?limit=30")
    assert len(r.get_json()) == 30
    assert int(r.headers["X-DB-Queries"]) == 1


def test_rest_rejects_bad_input(client):
    assert client.get("/api/tasks?status=nope").status_code == 422
    assert client.get("/api/tasks?limit=abc").status_code == 422
    assert client.post("/api/tasks", json={"title": "", "property_id": 1}).status_code == 422
    assert client.post("/api/tasks", json={"title": "x", "property_id": 999}).status_code == 422
    assert client.post("/api/tasks", data="notjson").status_code == 422


def test_create_and_update_roundtrip(client):
    r = client.post("/api/tasks", json={"title": "Replace smoke detector battery", "property_id": 2, "type": "maintenance", "priority": "urgent"})
    assert r.status_code == 201
    tid = r.get_json()["id"]
    assert client.patch(f"/api/tasks/{tid}", json={"status": "done"}).get_json()["status"] == "done"
    assert client.patch(f"/api/tasks/{tid}", json={"status": "bogus"}).status_code == 422
    assert client.patch("/api/tasks/9999", json={"status": "done"}).status_code == 404


def test_graphql_narrow_query_is_one_statement(client):
    r, body = gql(client, "{ tasks(limit: 30) { id title status } }")
    assert len(body["data"]["tasks"]) == 30
    assert int(r.headers["X-DB-Queries"]) == 1


def test_graphql_nested_query_joins_instead_of_n_plus_one(client):
    r, body = gql(client, "{ tasks(limit: 30) { id property { name } assignee { name } } }")
    assert body["data"]["tasks"][0]["property"]["name"]
    assert int(r.headers["X-DB-Queries"]) == 1


def test_graphql_properties_with_tasks_is_bounded(client):
    r, body = gql(client, "{ properties { name tasks { title assignee { name } } } }")
    assert len(body["data"]["properties"]) == 6
    assert int(r.headers["X-DB-Queries"]) <= 2


def test_graphql_mutation_and_variables(client):
    _, body = gql(client, "mutation($id: Int!, $s: String!) { updateTaskStatus(id: $id, status: $s) { id status } }", {"id": 1, "s": "done"})
    assert body["data"]["updateTaskStatus"] == {"id": 1, "status": "done"}
    assert client.get("/api/tasks?limit=1").get_json()[0]["status"] == "done"


def test_graphql_mutation_invalid_status_is_an_error(client):
    _, body = gql(client, 'mutation { updateTaskStatus(id: 1, status: "bogus") { id } }')
    assert body["errors"]


def test_graphql_validation_error_and_bad_body(client):
    _, body = gql(client, "{ tasks { nonexistent } }")
    assert "errors" in body and "data" not in body
    assert client.post("/graphql", json={}).status_code == 400


def test_rest_and_graphql_agree(client):
    rest = {t["id"]: t["status"] for t in client.get("/api/tasks?limit=200").get_json()}
    _, body = gql(client, "{ tasks(limit: 200) { id status } }")
    assert {t["id"]: t["status"] for t in body["data"]["tasks"]} == rest


def test_triage_uses_model_when_valid(client):
    r = client.post("/api/triage", json={"text": "Hot tub is not heating"}).get_json()
    assert r == {"type": "maintenance", "priority": "urgent", "title": "Hot tub heater", "source": "model (test)"}


@pytest.mark.parametrize("reply", ["sorry I cannot", '{"type": "weird", "priority": "urgent", "title": "x"}', '{"type": "cleaning", "priority": "normal"}'])
def test_triage_invalid_model_reply_falls_back_to_rules(reply):
    out = triage.triage("The bathroom smells and the sheets are dirty", caller=_caller(reply))
    assert out["type"] == "cleaning" and out["source"].startswith("keyword rules")


def test_triage_gateway_down_falls_back_and_says_so():
    out = triage.triage("Guest locked out, broken lock", caller=_caller(OSError("down")))
    assert (out["type"], out["priority"]) == ("maintenance", "urgent")
    assert "unavailable" in out["source"]


def test_triage_requires_text(client):
    assert client.post("/api/triage", json={"text": "  "}).status_code == 422


def test_file_database_persists_between_app_instances(tmp_path):
    url = f"sqlite:///{tmp_path}/t.db"
    a = create_app(db_url=url).test_client()
    a.patch("/api/tasks/1", json={"status": "done"})
    assert create_app(db_url=url).test_client().get("/api/tasks?limit=1").get_json()[0]["status"] == "done"
