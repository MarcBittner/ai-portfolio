from fastapi.testclient import TestClient

from desk.api import app
from desk.data import FIXES, LINES
from desk.plan import schedule, state, tie_out

client = TestClient(app)
ALL = set(FIXES)


def gaps(fixes):
    return {r["account"]: r["gap"] for r in tie_out(fixes)["rows"] if r["records"]}


def test_the_old_books_balance():
    assert round(sum(r["old"] for r in tie_out(set())["rows"]), 2) == 0
    assert len({line.id for line in LINES}) == len(LINES)


def test_each_defect_shows_until_fixed():
    assert tie_out(ALL)["out"] == 0 and tie_out(ALL)["imbalance"] == 0
    assert gaps(ALL - {"map"}) == {"1250": -96400.0}
    assert gaps(ALL - {"vendor"}) == {"2000": -21460.0}
    assert gaps(ALL - {"sign"}) == {"2300": 177400.0}
    assert gaps(ALL - {"parent"}) == {"2000": -148000.0, "2650": 148000.0}
    assert gaps(ALL - {"rate"}) == {"1000": 52220.0, "1200": 21644.0, "2000": -7504.0}


def test_a_late_load_misses_the_rollback_hour():
    assert schedule({})["finish"] == 39 and schedule({})["signed"] == 31
    late = schedule({"load": 12})
    assert late["signed"] == 43
    assert [g["ok"] for g in state(ALL, {"load": 12}, True)["gates"]] == [True, False, True, True]
    assert schedule({"occ": 4})["finish"] == 39


def test_go_needs_all_four_gates_and_close_follows():
    assert state(ALL, {}, True)["go"] is True
    assert state(ALL, {}, False)["go"] is False
    assert state(ALL - {"sign"}, {}, True)["go"] is False
    assert all(c["ready"] for c in state(ALL, {}, True)["close"])
    assert not any(c["ready"] for c in state(set(), {}, True)["close"])
    assert state(ALL, {}, True)["note"].startswith("GO ")


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert "cutover desk" in client.get("/").text
    assert client.post("/api/state", json={}).json()["go"] is False
    assert client.post("/api/state", json={"delays": {"nope": 1}}).status_code == 422
    assert client.post("/api/state", json={"delays": {"load": 99}}).status_code == 422
