from fastapi.testclient import TestClient

from sync_desk.api import app

client = TestClient(app)
ALL = {"upsert": True, "version_check": True, "retry": True, "dead_letter": True}


def run(**guards):
    return client.post("/api/run", json=guards).json()


def test_unguarded_flow_loses_doubles_and_goes_stale():
    result = run()
    assert result["lost"] == ["M-2004", "T-5"]
    assert result["duplicated"] == ["C-102", "M-2002"]
    assert result["stale"] == ["M-2002"]


def test_all_guards_reconcile_and_park_the_bad_record():
    result = run(**ALL)
    assert result["clean"]
    assert [p["key"] for p in result["parked"]] == ["T-5"]
    assert sum(c["warehouse"] for c in result["counts"]) == 13


def test_each_guard_is_needed():
    for guard in ALL:
        assert not run(**{**ALL, guard: False})["clean"], guard


def test_compare_finds_missing_doubled_extra_and_changed():
    result = client.post(
        "/api/compare",
        json={"key": "id", "source": "id;s\n1;open\n2;open\n3;x", "target": "id,s\n1,shut\n3,x\n3,x\n9,y"},
    ).json()
    assert result["missing"] == ["2"]
    assert result["duplicated_in_target"] == ["3"]
    assert result["extra"] == ["9"]
    assert result["changed"] == [{"key": "1", "column": "s", "source": "open", "target": "shut"}]
    assert not result["clean"]


def test_bad_input_names_the_field():
    for body, field in [
        ({"key": "id", "source": "", "target": "id\n1"}, "source"),
        ({"key": "nope", "source": "id\n1", "target": "id\n1"}, "key"),
        ({"key": "id", "source": "id\n1"}, "target"),
    ]:
        answer = client.post("/api/compare", json=body)
        assert answer.status_code == 422
        assert answer.json()["error"]["field"] == field
    assert client.get("/api/access?role=ROOT").json()["error"]["field"] == "role"
    assert client.get("/api/lineage?field=x").json()["error"]["field"] == "field"


def test_lineage_and_role_masking():
    impact = client.get("/api/lineage?field=billing.time_entry.hours").json()
    assert [c["column"] for c in impact["columns"]] == ["fct_time.hours", "fct_time.amount"]
    tables = client.get("/api/access?role=MATTER_TEAM").json()["tables"]
    assert [m["matter_id"] for m in tables["matter"]] == ["M-2001", "M-2003"]
    assert {c["tax_id"] for c in tables["client"]} == {"••••"}
    assert len(tables["client"]) == 2
