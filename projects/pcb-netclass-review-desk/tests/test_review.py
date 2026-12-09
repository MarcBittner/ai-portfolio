from fastapi.testclient import TestClient

from pcbreview import assist, evalrun
from pcbreview.api import app
from pcbreview.board import sample
from pcbreview.fixes import propose
from pcbreview.rules import check

client = TestClient(app)


def by_id(board):
    return {v["id"]: v for v in check(board)}


def test_sample_board_has_the_expected_violations():
    assert set(by_id(sample())) == {
        "width:VBUS_5V", "skew:USB_DN+USB_DP", "clearance:I2C_SCL+I2C_SDA", "width:3V3_RAIL", "vias:MOTOR_PWM"}


def test_verified_fixes_clear_their_violation_and_add_nothing():
    board = sample()
    found = by_id(board)
    for vid in ("width:VBUS_5V", "skew:USB_DN+USB_DP", "clearance:I2C_SCL+I2C_SDA"):
        fix = propose(board, found[vid])
        assert fix["ok"], fix
        after = set(by_id(fix["board"]))
        assert vid not in after and after <= set(found)
        assert fix["diff"][0]["lines"]


def test_widening_into_a_neighbour_is_refused():
    fix = propose(sample(), by_id(sample())["width:3V3_RAIL"])
    assert not fix["ok"]
    assert "clearance" in fix["reason"]


def test_vias_are_left_to_a_person():
    assert not propose(sample(), by_id(sample())["vias:MOTOR_PWM"])["ok"]


def test_classifying_the_48v_net_reveals_a_hidden_violation():
    step = {"kind": "assign", "target": "VIN_48V", "value": "high_voltage"}
    r = client.post("/api/review", json={"steps": [step]}).json()
    hidden = next(v for v in r["violations"] if v["id"] == "clearance:TEMP_SENSE+VIN_48V")
    assert hidden["fix"]["ok"]
    assert r["unclassified"] == []
    fixed = client.post("/api/review", json={"steps": [step, {"kind": "fix", "target": hidden["id"]}]}).json()
    assert hidden["id"] not in {v["id"] for v in fixed["violations"]}


def test_unverified_fix_cannot_be_applied():
    r = client.post("/api/review", json={"steps": [{"kind": "fix", "target": "width:3V3_RAIL"}]})
    assert r.status_code == 409


def test_without_a_model_the_page_still_answers_and_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    s = client.post("/api/suggest", json={"net": "VIN_48V"}).json()
    assert s["class"] == "high_voltage" and s["source"] == "name rules"
    e = client.post("/api/explain", json={"violation": "width:VBUS_5V"}).json()
    assert e["source"] == "checker" and "0.40" in e["text"]


def test_model_cannot_downgrade_a_high_voltage_net(monkeypatch):
    monkeypatch.setattr(assist.llm, "chat",
                        lambda *a: {"text": "signal", "tier": "t", "label": "m", "error": None})
    s = assist.suggest_class("VIN_48V", [], "x")
    assert s["class"] == "high_voltage" and "Overruled" in s["note"]


def test_model_explanation_with_an_invented_number_is_dropped(monkeypatch):
    monkeypatch.setattr(assist.llm, "chat",
                        lambda *a: {"text": "It will reach 140 degrees.", "tier": "t", "label": "m", "error": None})
    v = by_id(sample())["width:VBUS_5V"]
    assert assist.explain(v, propose(sample(), v), "x")["source"] == "checker"


def test_eval_gate_passes():
    result = evalrun.run()
    assert result["gate"] == "pass", result
    assert client.get("/api/eval").json()["gate"] == "pass"
