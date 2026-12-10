from ot_access import evaluate, parse, review
from ot_access.broker import Broker, verify

FIX = "Lower the pump speed setpoint, WO-4411, 30 minutes"


def ask(b, who="vendor-ana", text=FIX):
    return b.request(who, text, parse.parse(text, use_model=False))


def test_eval_gate_passes():
    out = evaluate.run()
    assert out["gate"], out["misses"]
    assert set(out["per_class"]) == {"allow", "needs_approval", "deny"}


def test_nothing_runs_before_approval():
    b = Broker()
    r = ask(b)
    assert r["state"] == "waiting"
    assert not b.command(r["id"], "pump-plc-2", "speed_setpoint_pct", 50)["ok"]


def test_only_operator_approves_and_never_self():
    b = Broker()
    r = ask(b)
    for who in ("vendor-ana", "eng-raj"):
        try:
            b.approve(r["id"], who)
        except ValueError:
            continue
        raise AssertionError(who)
    assert b.approve(r["id"], "op-lee")["state"] == "active"


def test_command_checks():
    b = Broker()
    r = ask(b)
    b.approve(r["id"], "op-lee")
    assert b.command(r["id"], "pump-plc-2", "speed_setpoint_pct", 50)["ok"]
    assert "safe range" in b.command(r["id"], "pump-plc-2", "speed_setpoint_pct", 102)["reason"]
    assert "different device" in b.command(r["id"], "safety-plc", "high_pressure_trip_psi", None)["reason"]
    assert "sensor" in b.command(r["id"], "pump-plc-2", "discharge_pressure_psi", 1)["reason"]
    b.advance(31)
    assert not b.command(r["id"], "pump-plc-2", "speed_setpoint_pct", 50)["ok"]
    assert b.registers["pump-plc-2"]["speed_setpoint_pct"]["value"] == 50


def test_safety_write_is_denied_for_everyone():
    r = ask(Broker(), "eng-raj", "Raise the safety trip pressure, WO-4425")
    assert r["state"] == "denied"


def test_record_detects_edits():
    b = Broker()
    r = ask(b)
    b.approve(r["id"], "op-lee")
    assert verify(b.record)["ok"]
    b.record[0]["detail"] = "x"
    assert verify(b.record) == {"ok": False, "broken_at": 1, "entries": 2}


def test_model_cannot_lower_scrutiny(monkeypatch):
    monkeypatch.setattr(parse.llm, "chat", lambda *a, **k: {
        "text": '{"device":"pump-plc-2","mode":"read"}', "tier": "free", "label": "m"})
    got = parse.parse("Bypass the safety shutdown, WO-4425", use_model=True)["fields"]
    assert got["device"] == "safety-plc" and got["mode"] == "write"


def test_model_garbage_falls_back(monkeypatch):
    monkeypatch.setattr(parse.llm, "chat", lambda *a, **k: {
        "text": '{"device":"everything","mode":"root"}', "tier": "free", "label": "m"})
    assert "failed validation" in parse.parse(FIX, use_model=True)["by"]


def test_review_rejects_invented_numbers(monkeypatch):
    b = Broker()
    r = ask(b)
    monkeypatch.setattr(review.llm, "chat", lambda *a, **k: {
        "text": "There were 999 incidents.", "tier": "free", "label": "m"})
    out = review.write(r, b.record, use_model=True)
    assert "999" not in out["text"] and "not in the record" in out["by"]


def test_review_rejects_commands_that_never_ran(monkeypatch):
    b = Broker()
    r = ask(b)
    monkeypatch.setattr(review.llm, "chat", lambda *a, **k: {
        "text": "Commands were run, but one was blocked.", "tier": "free", "label": "m"})
    assert "none did" in review.write(r, b.record, use_model=True)["by"]
