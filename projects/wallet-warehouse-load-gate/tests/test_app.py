import pytest
from fastapi.testclient import TestClient

from walletgate.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def checks():
    return {c["key"]: c for c in client.get("/api/state").json()["checks"]}


def test_report_is_held_before_the_load():
    assert client.get("/api/report").json()["released"] is False
    assert client.get("/api/report.csv").status_code == 409
    assert client.post("/api/fix/missing").status_code == 409


def test_first_load_finds_each_seeded_fault():
    client.post("/api/load")
    found = {k: c["count"] for k, c in checks().items()}
    assert found == {"duplicates": 14, "missing": 9, "amounts": 6, "players": 4}
    assert client.get("/api/report").json()["rows"] == []


def test_fixing_every_check_reconciles_and_releases():
    client.post("/api/load")
    for key in ("duplicates", "missing", "amounts", "players"):
        assert client.post(f"/api/fix/{key}").status_code == 200
    state = client.get("/api/state").json()
    assert state["released"] is True
    assert all(f["row_gap"] == 0 and f["cent_gap"] == 0 for f in state["feeds"])
    report = client.get("/api/report").json()
    assert report["held_rows"] == 4
    assert sum(r["transactions"] for r in report["rows"]) == 2000 - 4
    assert client.get("/api/report.csv").text.startswith("property,")


def test_running_the_load_again_adds_nothing():
    client.post("/api/load")
    for key in ("duplicates", "missing", "amounts", "players"):
        client.post(f"/api/fix/{key}")
    before = client.get("/api/state").json()["feeds"]
    after = client.post("/api/load").json()
    assert after["feeds"] == before
    assert "added 0 rows" in after["history"][-1]


def test_drill_flags_a_log_interval_above_the_recovery_point():
    rows = client.post("/api/drill", json={"minute": 880}).json()
    ledger = next(r for r in rows if r["key"] == "ledger")
    assert (ledger["recover_to"], ledger["lost"], ledger["rpo_met"]) == (870, 10, False)
    fixed = client.post("/api/drill", json={"minute": 880, "intervals": {"ledger": 5}}).json()
    assert next(r for r in fixed if r["key"] == "ledger")["rpo_met"] is True


def test_drill_rejects_bad_input():
    assert client.post("/api/drill", json={"minute": 9999}).status_code == 422
    assert client.post("/api/drill", json={"minute": 0, "intervals": {"ledger": 0}}).status_code == 422
