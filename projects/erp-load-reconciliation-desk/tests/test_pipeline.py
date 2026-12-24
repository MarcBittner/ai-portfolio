import pytest
from fastapi.testclient import TestClient

from loaddesk import mapping, pipeline
from loaddesk.api import app

FIX = {"tue": "newest_copy_only", "wed": "credits_subtract", "thu": "keep_unknown_customers",
       "fri": "read_net_amount"}
client = TestClient(app)


def failed(result):
    return [c["id"] for c in result["checks"] if c["status"] == "fail"]


def test_normal_night_publishes():
    r = pipeline.run("mon")
    assert r["published"] and r["rows_delivered"] == r["rows_loaded"] == 54
    assert all(m["difference"] == 0 for m in r["reconciliation"])


@pytest.mark.parametrize("night", list(FIX))
def test_each_fault_blocks_and_its_repair_publishes(night):
    broken = pipeline.run(night)
    assert not broken["published"] and broken["note"].startswith("Load blocked")
    assert broken["report"] == pipeline.run("mon")["report"]
    assert pipeline.run(night, [FIX[night]])["published"]


def test_failures_name_the_cause():
    assert failed(pipeline.run("tue")) == ["unique_lines"]
    assert failed(pipeline.run("wed")) == ["credit_sign"]
    assert failed(pipeline.run("thu")) == ["rows_accounted"]
    assert "net_amount" in pipeline.run("fri")["error"]


def test_wrong_repair_does_not_publish():
    assert not pipeline.run("tue", ["credits_subtract"])["published"]


def test_unknown_customer_stays_as_a_warning():
    r = pipeline.run("thu", ["keep_unknown_customers"])
    assert [c["id"] for c in r["checks"] if c["status"] == "warn"] == ["known_customer"]
    assert any(row["customer"] == "Unknown customer" for row in r["report"])


def test_every_mapped_column_exists():
    import duckdb

    con = duckdb.connect()
    pipeline._land(con, "mon", dict.fromkeys(mapping.RULES, False))
    con.execute("CREATE TABLE load_rules AS SELECT false AS newest_copy_only, false AS credits_subtract, "
                "false AS keep_unknown_customers")
    for name in ("01_stage.sql", "02_dimensions.sql", "03_fact.sql"):
        con.execute(pipeline.sql_files()[name])
    cols = set(con.execute("SELECT table_name, column_name FROM information_schema.columns").fetchall())
    assert not [(t, c) for _, _, t, c, _ in mapping.MAPPING if (t, c) not in cols]


def test_api():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert len(client.get("/api/setup").json()["nights"]) == 5
    assert client.get("/api/run/tue?rule=newest_copy_only").json()["published"]
    assert client.get("/api/run/nope").status_code == 404
    assert client.get("/api/source/fri").text.splitlines()[0].count("net_amount") == 1
    assert "| Source |" in client.get("/mapping.md").text
