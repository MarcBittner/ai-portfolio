from datetime import date

import sqlglot
from fastapi.testclient import TestClient

from waveplan.analyze import analyze, convert, references
from waveplan.main import app
from waveplan.plan import make_plan, schedule, waves

OBJECTS = analyze()
BY_NAME = {o["name"]: o for o in OBJECTS}
client = TestClient(app)


def test_forty_objects_and_every_converted_statement_reads_as_databricks():
    assert len(OBJECTS) == 40
    converted = [s for o in OBJECTS for s in o["converted"]]
    assert len(converted) > 30
    for statement in converted:
        assert "${" not in statement
        sqlglot.parse_one(statement, read="databricks")


def test_what_cannot_be_converted_needs_a_person():
    for name in ("etl.load_dim_customer", "etl.load_fact_inventory", "etl.close_month", "etl.purge_old_stock", "etl.load_fact_sales"):
        assert BY_NAME[name]["status"] == "rewrite" and BY_NAME[name]["why"]
        assert "not converted" in BY_NAME[name]["new_sql"]
    assert convert("SELECT @@ROWCOUNT")[0] is None
    assert convert("SELECT dbo_made_up_fn(a) FROM stg.sales_line")[0] is None
    assert BY_NAME["dw.dim_product"]["status"] == "finish"


def test_dependencies_come_from_the_sql_and_order_the_waves():
    assert references("SELECT 'dw.fact_sales' FROM stg.store", {"dw.fact_sales", "stg.store"}) == ({"stg.store"}, set())
    assert "etl.load_dim_supplier" in BY_NAME["etl.load_dim_product"]["needs"]
    level = {o["name"]: n for n, layer in enumerate(waves(OBJECTS)) for o in layer}
    assert all(level[need] < level[o["name"]] for o in OBJECTS for need in o["needs"])


def test_nobody_does_two_things_at_once():
    for wave in schedule(waves(OBJECTS), 3)[0]:
        for a in wave["jobs"]:
            clash = [b for b in wave["jobs"] if b is not a and b["engineer"] == a["engineer"]]
            assert all(b["start"] >= a["end"] or a["start"] >= b["end"] for b in clash)


def test_one_engineer_fewer_moves_the_date_and_the_holder():
    two, one = make_plan(OBJECTS, 2, None), make_plan(OBJECTS, 1, None)
    assert one["end"] > two["end"]
    assert two["holder"]["name"] != one["holder"]["name"]


def test_a_week_off_moves_every_later_date():
    plain, off = make_plan(OBJECTS, 2, None), make_plan(OBJECTS, 2, date(2027, 2, 8))
    assert off["end"] > plain["end"] and off["working_days"] == plain["working_days"]
    for wave in off["waves"]:
        assert not "2027-02-08" <= wave["start"] <= "2027-02-14"
        assert not "2027-02-08" <= wave["end"] <= "2027-02-14"


def test_api_answers_and_refuses():
    assert client.get("/health").json()["objects"] == 40
    assert "Make the plan" in client.get("/").text
    assert client.get("/api/plan").json()["engineers"] == 2
    assert client.get("/api/object/mart.sales_by_year").json()["status"] == "auto"
    assert client.get("/api/object/nope").status_code == 404
    for bad in ("engineers=0", "engineers=7", "off=2030-01-01"):
        assert client.get(f"/api/plan?{bad}").status_code == 422
