import pytest
from fastapi.testclient import TestClient

from pocbench import data, query
from pocbench.api import app

client = TestClient(app)


def test_query_joins_the_tables_and_finds_leavers_with_email():
    rows = client.post("/api/query", json={"filter": 'status = "terminated" and email = "yes"'}).json()["rows"]
    hr, _, _, apps = data.rows()
    email = {a[0] for a in apps if a[1] == "yes"}
    assert [r["employee_id"] for r in rows] == [h[0] for h in hr if h[4] == "terminated" and h[0] in email]
    assert rows


@pytest.mark.parametrize("text,field", [
    ("colour = red", "colour"), ("salary > lots", "salary"), ("department > 3", "department"),
    ("department = Sales xor status = active", "xor"), ("department =", "department"),
])
def test_wrong_filter_names_the_problem(text, field):
    res = client.post("/api/query", json={"filter": text})
    assert res.status_code == 422 and field in res.json()["error"]


def test_hostile_text_is_a_value_not_sql():
    sql, values = query.compile_sql("""name = "x' OR 1=1 --" """)
    assert "1=1" not in sql and values == ["x' OR 1=1 --"]
    assert query.run(data.connect(), """name = "x' OR 1=1 --" """)[2] == []


def test_event_runs_actions_only_when_trigger_and_filter_match():
    rule = {"trigger": "left", "filter": 'department = "Sales"', "actions": ["revoke_access"]}
    sales = client.post("/api/preview", json=rule).json()["matches"][0]["employee_id"]
    other = next(h[0] for h in data.rows()[0] if h[2] != "Sales")

    def send(event, who):
        return client.post("/api/events", json={"event": event, "employee_id": who, "rule": rule}).json()

    assert [a["action"] for a in send("left", sales)["actions"]] == ["revoke_access"]
    assert send("left", other)["actions"] == [] and send("hired", sales)["actions"] == []


def test_api_errors_name_the_field():
    rule = {"trigger": "left", "actions": ["revoke_access"]}
    bad = client.post("/api/events", json={"event": "left", "employee_id": "bob", "rule": rule})
    assert bad.status_code == 422 and "employee_id" in bad.json()["error"]
    gone = client.post("/api/events", json={"event": "left", "employee_id": "E9999", "rule": rule})
    assert gone.status_code == 404 and "E9999" in gone.json()["error"]
    assert client.post("/api/events", content="{", headers={"content-type": "application/json"}).status_code == 400
    assert client.post("/api/query", json={"filter": "a" * 5000}).status_code == 413
    assert client.get("/").status_code == 200
