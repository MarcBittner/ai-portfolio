"""Against a real PostgreSQL (DATABASE_URL)."""
import json
from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from fastapi.testclient import TestClient

from reach import db, world
from reach.api import app

client = TestClient(app)
END = (datetime.now(UTC).date() + timedelta(days=30)).isoformat()
ME = "pipeline_cedar_valley"


@pytest.fixture(scope="module", autouse=True)
def database():
    db.load()


def ask(policy=None, columns=None, tenant="cedar-valley"):
    body = {"tenant": tenant, "columns": columns or world.DEFAULT, "end": END}
    if policy:
        body["policy"] = json.dumps(policy)
    r = client.post("/api/review", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    return out, {row["id"]: row for row in out["rows"]}


def edited(fn):
    policy = json.loads(ask()[0]["policy"])
    fn(policy["Statement"][0])
    return ask(policy)


def test_the_generated_change_reaches_what_was_asked_and_nothing_else():
    out, rows = ask()
    assert out["passes"], out["stops"]
    assert [k for k, r in rows.items() if r["can"]] == ["own"]
    assert rows["name"]["evidence"][0]["answer"] == "permission denied for table patients"
    assert rows["tenant"]["evidence"][0]["answer"] == "0 rows of other hospitals"
    assert f"dbuser:db-MADEUPREPLICA000001/{ME}" in out["terraform"]
    assert "USING (tenant_id = 'cedar-valley')" in out["sql"]


def test_a_star_for_the_database_user_opens_the_other_hospitals():
    out, rows = edited(lambda s: s.update(Resource=[world.arn("replica", "*")]))
    assert not out["passes"]
    assert all(rows[k]["can"] for k in ("tenant", "name", "table", "user"))
    assert not rows["write"]["can"]
    assert rows["tenant"]["evidence"][-1]["answer"] == "12 rows of other hospitals"


def test_allowing_the_primary_stops_the_check_with_only_the_network_left():
    out, rows = edited(lambda s: s["Resource"].append(world.arn("primary", ME)))
    assert not out["passes"]
    assert rows["primary"]["locks"] == {"IAM": "passes", "Network": "stops", "Database": "passes"}
    assert not rows["primary"]["can"]


def test_star_and_primary_leave_writes_to_the_network_alone():
    _, rows = edited(lambda s: s.update(Resource="*"))
    assert rows["write"]["locks"] == {"IAM": "passes", "Network": "stops", "Database": "passes"}


def test_removing_the_date_and_adding_an_action_are_caught():
    _, rows = edited(lambda s: s.pop("Condition"))
    assert rows["late"]["can"]
    _, rows = edited(lambda s: s.update(Action=["rds-db:connect", "s3:GetObject"]))
    assert rows["aws"]["can"]


def test_asking_for_the_name_needs_a_person():
    out, rows = ask(columns={**world.DEFAULT, "patients": ["patient_id", "patient_name"]})
    assert rows["name"]["can"] and not out["passes"]


def test_a_policy_that_names_nobody_reaches_nothing():
    out, rows = edited(lambda s: s.update(Effect="Deny"))
    assert not any(r["can"] for r in rows.values()) and not out["passes"]


def test_nothing_is_left_behind():
    ask(tenant="north-ridge")
    with psycopg.connect(db.DSN) as c:
        assert c.execute("SELECT count(*) FROM pg_roles WHERE rolname LIKE 'pipeline%'").fetchone()[0] == 0
        assert c.execute("SELECT count(*) FROM pg_policies WHERE schemaname = 'clinical'").fetchone()[0] == 4
        assert c.execute("SELECT count(*) FROM clinical.escalations").fetchone()[0] == 9


def test_refusals_say_why():
    base = {"tenant": "cedar-valley", "columns": world.DEFAULT, "end": END}
    for change, word in (({"tenant": "x"}, "hospital"), ({"columns": {}}, "column"), ({"end": "2000-01-01"}, "end date"),
                         ({"columns": {"messages": ["body; DROP"]}}, "column"), ({"policy": "{"}, "JSON")):
        r = client.post("/api/review", json={**base, **change})
        assert r.status_code == 400 and word in r.json()["error"], r.text
    assert client.post("/api/review", json={**base, "policy": "x" * 5000}).status_code == 422
