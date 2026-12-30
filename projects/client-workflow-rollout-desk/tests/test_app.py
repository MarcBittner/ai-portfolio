import pytest
from fastapi.testclient import TestClient

from rolloutdesk import reader, rollout
from rolloutdesk.api import app
from rolloutdesk.data import ORDERS

ALL = list(reader.RULES)
client = TestClient(app)


def decisions(rows):
    held = [r for r in rows if r["state"] == "held"]
    return {r["id"]: ({"action": "approve", **r["truth"]} if r["truth"]["sku"] else {"action": "reject"}) for r in held}


def test_first_version_lets_wrong_orders_through_and_the_rules_stop_them():
    first = client.post("/api/run", json={}).json()["count"]
    fixed = client.post("/api/run", json={"rules": ALL}).json()["count"]
    assert first["wrong_auto"] == 6
    assert fixed["wrong_auto"] == 0
    assert fixed["duplicate"] == 1


@pytest.mark.parametrize("mode", list(rollout.ERP_MODES))
def test_go_only_after_rules_and_decisions_and_each_order_lands_once(mode):
    rows = client.post("/api/run", json={"rules": ALL}).json()["rows"]
    waiting = client.post("/api/rollout", json={"rules": ALL, "erp_mode": mode}).json()
    assert not waiting["ready"]
    done = client.post("/api/rollout", json={"rules": ALL, "decisions": decisions(rows), "erp_mode": mode}).json()
    assert done["ready"], done["note"]
    keys = [o["key"] for o in done["erp"]]
    assert len(keys) == len(set(keys)) == len(ORDERS) - 2  # one repeat, one rejected


def test_a_persons_wrong_entry_blocks_go_and_bad_input_names_the_field():
    rows = client.post("/api/run", json={"rules": ALL}).json()["rows"]
    d = decisions(rows)
    d["m06"] = {**d["m06"], "qty": 10}
    assert not client.post("/api/rollout", json={"rules": ALL, "decisions": d}).json()["ready"]
    d["m06"] = {**d["m06"], "qty": 0}
    r = client.post("/api/rollout", json={"rules": ALL, "decisions": d})
    assert r.status_code == 422 and r.json()["detail"].startswith("qty:")


def test_a_model_answer_is_held_to_the_message():
    got = reader.parse_model('x {"sku": "HF-100", "qty": 999, "date": "2027-01-08"} y')
    _, why = reader.check("12 brass elbow by 2027-01-08", got, set())
    assert why == ["quantity 999 is not written in the message"]
    assert reader.parse_model("not json") is None and reader.parse_model('{"2027": {}}') is None


def test_triage_and_page():
    steps = client.get("/api/start").json()["steps"]
    ways = {s["id"]: s["way"] for s in client.post("/api/triage", json={"steps": steps}).json()["steps"]}
    assert ways["portal"] == "Plain API integration" and ways["email"].startswith("LLM") and ways["credit"] == "A person decides"
    assert "Guided tour" in client.get("/").text
