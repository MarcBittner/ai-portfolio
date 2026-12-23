import re

import pytest
from fastapi.testclient import TestClient

from claimload import data, pipeline
from claimload.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset", json={})


def test_every_file_ties_to_its_control_total():
    db = pipeline.build(data.MONTHS, {})
    for r in pipeline.reconciliation(db, data.MONTHS):
        assert r["difference"] == 0, r
        assert r["rows_sent"] == r["rows_loaded"] + r["rows_held"], r


def test_planted_faults_are_held_with_reasons():
    state = client.post("/api/load-next", json={}).json()
    reasons = sorted(h["reason"] for h in state["held"] if h["line_id"].startswith("2026-11"))
    assert "Same policy sent twice" in reasons
    assert any(r.startswith("Loss date is outside the policy term, 2026-11-") for r in reasons)
    assert any(r.startswith("Expiry date is not after the effective date, ") for r in reasons)
    assert "No accepted policy has this number" in reasons


def test_formatting_faults_are_cleaned_not_held():
    db = pipeline.build(data.MONTHS, {})
    states = {r[0] for r in db.execute("SELECT state FROM silver_premium")}
    assert states <= set(data.STATES)
    assert "," in data.as_csv("2026-11", "premium").split("\n")[2].split('"')[1]


def test_correcting_the_policy_number_loads_the_claim():
    state = client.post("/api/load-next", json={}).json()
    row = next(h for h in state["held"] if h["suggested"])
    after = client.post("/api/correct", json={"line_id": row["line_id"], "values": row["suggested"]}).json()
    assert len(after["held"]) == len(state["held"]) - 1
    assert after["report"]["total"]["claims"] == state["report"]["total"]["claims"] + 1
    assert after["report"]["total"]["loss_ratio"] > state["report"]["total"]["loss_ratio"]


def test_bad_corrections_are_refused():
    held = client.get("/api/state").json()["held"][0]
    bad = {"line_id": held["line_id"], "values": {"paid_amount": "lots"}}
    assert client.post("/api/correct", json=bad).status_code == 422
    other = {"line_id": held["line_id"], "values": {"claim_number": "x"}}
    assert client.post("/api/correct", json=other).status_code == 422


def test_load_twice_does_not_double_count():
    a = pipeline.report(pipeline.build(data.MONTHS[:1], {}))
    b = pipeline.report(pipeline.build(data.MONTHS[:1], {}))
    assert a == b
    client.post("/api/load-next", json={})
    assert client.post("/api/load-next", json={}).status_code == 409


def test_earned_premium_never_exceeds_written():
    total = pipeline.report(pipeline.build(data.MONTHS, {}))["total"]
    assert 0 < total["earned"] < total["written"]
    assert 0.3 < total["loss_ratio"] < 1.0


def test_dax_names_only_real_tables_columns_and_measures():
    db = pipeline.build(data.MONTHS, {})
    measures = pipeline.measures()
    assert set(measures) == set(pipeline.MEASURE_COLUMNS)
    text = pipeline.MODEL.read_text()
    for table, column in re.findall(r"(\w+)\[(\w+)\]", text):
        assert column in [r[1] for r in db.execute(f"PRAGMA table_info({table})")], f"{table}[{column}]"
    for table, column in re.findall(r"(?:fromColumn|toColumn): (\w+)\.(\w+)", text):
        assert column in [r[1] for r in db.execute(f"PRAGMA table_info({table})")], f"{table}.{column}"
    for dax in measures.values():
        for name in re.findall(r"(?<!\w)\[([^\]]+)\]", dax):
            assert name in measures
