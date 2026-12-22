from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from desk import rules
from desk.api import app
from desk.slo import BY_KEY, RULES, SERVICES, burn, firing, gate

client = TestClient(app)


def conversion(*actions):
    state = client.get("/api/state", params={"action": actions}).json()
    return state, next(s for s in state["services"] if s["key"] == "conversion-api")


def test_burn_rate_of_one_spends_exactly_the_budget():
    assert burn([0.001] * 60, 60, 0.001) == pytest.approx(1)


def test_a_short_spike_does_not_page():
    s = BY_KEY["conversion-api"]
    assert firing([0.0] * 4317 + [0.05] * 3, s) == []


def test_starting_position_pages_and_holds():
    _, c = conversion()
    assert c["gate"] == "HOLD"
    assert [a["severity"] for a in c["alerts"]].count("page") == 1


@pytest.mark.parametrize("action", ["restart", "scale"])
def test_restart_and_scaling_do_not_clear_the_page(action):
    _, c = conversion(action)
    assert any(a["severity"] == "page" for a in c["alerts"])


def test_rollback_clears_the_page_but_not_the_spent_budget():
    before = conversion()[1]["budget_left"]
    state, c = conversion("rollback")
    assert not any(a["severity"] == "page" for a in c["alerts"])
    assert c["budget_left"] < before
    assert state["available"] == {}
    assert state["evidence"]["database"]["wanted"] <= state["evidence"]["database"]["limit"]


@pytest.mark.parametrize("before", [[], ["restart"], ["scale"], ["restart", "scale"], ["scale", "restart"]])
def test_rollback_ends_the_page_whatever_was_tried_first(before):
    _, c = conversion(*before, "rollback")
    assert c["alerts"] == [] and c["gate"] == "SHIP"


def test_gate_policy():
    assert gate(0.2, [])[0] == "SHIP"
    assert gate(0.8, [])[0] == "CAUTION"
    assert gate(1.0, [])[0] == "HOLD"
    assert gate(0.2, [{"severity": "page"}])[0] == "HOLD"


def test_gate_endpoint_status_codes():
    assert client.get("/api/gate/conversion-api").status_code == 409
    assert client.get("/api/gate/reporting-api").status_code == 409
    assert client.get("/api/gate/click-redirect").json()["gate"] == "SHIP"
    assert client.get("/api/gate/nope").status_code == 404


def test_incident_record_uses_the_run():
    text = client.get("/api/incident", params={"action": ["restart", "rollback"]}).text
    assert "mitigated" in text and "Restart the pods, Roll back to v2.40" in text
    assert "OPEN" in client.get("/api/incident").text


def test_committed_prometheus_rules_match_the_policy():
    committed = (Path(__file__).parents[1] / "deploy" / "slo-rules.yaml").read_text()
    assert committed == rules.render()
    assert len(yaml.safe_load(committed)["groups"][0]["rules"]) == len(SERVICES) * len(RULES)


def test_page_and_health():
    assert "Error budget desk" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
