import pytest
from fastapi.testclient import TestClient

from drugcost import app as web
from drugcost import pipeline


@pytest.fixture
def client():
    c = TestClient(web.app)
    c.post("/api/reset")
    return c


def publish(c):
    state = c.post("/api/run").json()
    bad = state["clean_checks"][2]["holdable"][0]
    return c.post("/api/hold", json={"ndc": bad["ndc"], "effective_date": bad["effective_date"], "reason": "package price"}).json()


def test_bad_vendor_file_blocks_publishing(client):
    state = client.post("/api/run").json()
    raw = {c["check"]: c["failing"] for c in state["raw_checks"]}
    clean = {c["check"]: c["failing"] for c in state["clean_checks"]}
    assert raw["NDC joins to claims"] > 0 and raw["One row per NDC and date"] == 2
    assert clean == {"NDC joins to claims": 0, "One row per NDC and date": 0, "Price change is plausible": 1}
    assert state["published"] is False
    assert client.get("/api/drivers").status_code == 409


def test_hold_publishes_and_drivers_add_up(client):
    assert publish(client)["published"] is True
    t = client.get("/api/drivers").json()["total"]
    assert t["price_effect"] + t["volume_effect"] + t["mix_effect"] == pytest.approx(t["cost_q3"] - t["cost_q2"], abs=0.01)
    assert web.run.rows("select count(*) n from fct_claim_fills")[0]["n"] == web.run.rows("select count(*) n from claims")[0]["n"]


def test_hold_only_accepts_a_waiting_price(client):
    client.post("/api/run")
    r = client.post("/api/hold", json={"ndc": "0" * 11, "effective_date": "2026-07-01", "reason": "because"})
    assert r.status_code == 409


def test_savings_name_a_cheaper_equivalent(client):
    publish(client)
    savings = client.get("/api/drivers").json()["savings"]
    assert savings[0]["brand_drug"] == "Arvelix pen" and savings[0]["quarterly_savings"] > 0
    assert all(s["switch_per_day"] < s["brand_per_day"] for s in savings)


@pytest.mark.parametrize("role,sees_name,sees_zip", [("analyst", False, True), ("pharmacist", True, True), ("ml", False, False)])
def test_columns_masked_by_role(client, role, sees_name, sees_zip):
    publish(client)
    body = client.get("/api/fills", params={"drug": "Arvelix pen", "role": role}).json()
    row = body["rows"][0]
    assert (row["member_name"] != "masked") is sees_name
    assert (row["zip3"] != "masked") is sees_zip
    assert body["audit"][0]["identifiers_shown"] is sees_name


def test_small_groups_are_suppressed(client):
    publish(client)
    rows = client.get("/api/extract").json()
    assert any(r["suppressed"] for r in rows)
    assert all((r["members"] is None) if r["suppressed"] else r["members"] >= 11 for r in rows)


def test_every_column_is_documented_and_tagged():
    con = pipeline.Run()
    con.run()
    bad = con.clean_checks[2]["holdable"][0]
    con.hold(bad["ndc"], bad["effective_date"], "package price")
    for model in pipeline.schema()["models"]:
        built = [r[0] for r in con.con.execute(f"describe {model['name']}").fetchall()]
        assert [c["name"] for c in model["columns"]] == built, model["name"]
        assert all(c["description"] and c["config"]["meta"]["phi"] in {"none", "quasi", "health", "identifier"} for c in model["columns"])
