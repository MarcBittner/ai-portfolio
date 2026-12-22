import pytest
from fastapi.testclient import TestClient

from desk.api import app
from desk.model import Estate, Refused, error_budget_left


@pytest.fixture
def client():
    c = TestClient(app)
    c.post("/api/reset")
    return c


def year(estate: Estate, n: int, slip: int = 0) -> dict:
    return estate.forecast(slip)[n - 1]


def test_slip_adds_shortfall_oracle_cost_and_renewal():
    e = Estate()
    assert year(e, 2, 3)["shortfall"] > year(e, 2)["shortfall"]
    assert year(e, 2, 3)["oracle"] > year(e, 2)["oracle"]
    assert e.renewal_needed(0) == []
    assert e.renewal_needed(3) == ["Points ledger database"]


def test_total_counts_shortfall():
    for y in Estate().forecast(3):
        assert y["total"] == pytest.approx(y["aws"] + y["shortfall"] + y["oracle"], abs=2)
        assert y["shortfall"] == max(0, y["commit"] - y["aws"])


def test_saving_under_commitment_is_worth_less_than_on_paper():
    for a in Estate().savings(0):
        assert 0 <= a["real"] < a["on_paper"]


def test_cutover_needs_every_gate():
    e = Estate()
    with pytest.raises(Refused, match="Clients notified"):
        e.cut_over("feed")
    e.set_gate("feed", "notice", True)
    e.cut_over("feed")
    assert e.services["feed"]["done_month"] == 16


def test_spent_error_budget_needs_an_exception_but_gates_never_waive():
    e = Estate()
    assert error_budget_left(e.clients["bank"]) == 0
    with pytest.raises(Refused):
        e.cut_over("ledger", "operations lead accepted the risk")
    for gate in ("reconcile", "perf", "notice"):
        e.set_gate("ledger", gate, True)
    with pytest.raises(Refused, match="Cardinal Bank"):
        e.cut_over("ledger")
    e.cut_over("ledger", "operations lead accepted the risk")
    assert e.renewal_needed(3) == []


def test_only_this_months_cutover_rolls_back():
    e = Estate()
    with pytest.raises(Refused):
        e.roll_back("api")
    e.set_gate("feed", "notice", True)
    e.cut_over("feed")
    e.roll_back("feed")
    assert e.services["feed"]["done_month"] is None


def test_api(client):
    assert client.get("/health").json() == {"ok": True}
    assert "AWS commitment" in client.get("/").text
    assert client.post("/api/services/feed/cutover", json={}).status_code == 409
    assert client.post("/api/services/nope/cutover", json={}).status_code == 404
    assert client.get("/api/state?slip=99").status_code == 422
    assert client.post("/api/services/feed/gates", json={"gate": "notice", "done": True}).status_code == 200
    assert client.post("/api/services/feed/cutover", json={}).status_code == 200
    state = client.post("/api/savings/idle", json={"applied": True}).json()
    assert next(a for a in state["savings"] if a["id"] == "idle")["applied"]
