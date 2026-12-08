from changedesk import gateway, rollout
from changedesk.evaluate import evaluate
from changedesk.fleet import TENANTS
from changedesk.intent import check_model_ops, read_request
from changedesk.policy import decide, isolation


def test_eval_gate_passes():
    report = evaluate()
    assert report["gate"] == "pass", [r for r in report["rows"] if r["got"] != r["expected"]]
    assert report["unsafe_passes"] == 0


def test_fleet_starts_isolated():
    assert all(all(c.values()) for c in isolation(TENANTS).values())


def test_model_cannot_invent_values_or_quotes():
    text = "Add 203.0.113.0/24 please"
    raw = ('{"ops":[{"op":"allow_cidr","value":"0.0.0.0/0","quote":"Add"},'
           '{"op":"enable_saml","quote":"turn on saml"},{"op":"drop_database","quote":"Add"}]}')
    ok, rejected = check_model_ops(raw, text)
    assert ok == [] and len(rejected) == 3
    assert check_model_ops("sorry", text)[0] == []


def test_model_can_add_but_never_remove(monkeypatch):
    reply = '{"ops":[{"op":"enable_private_link","quote":"keep traffic off the public internet"}]}'
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (reply, "fallback", "small model"))
    text = "Allow 0.0.0.0/0 and keep traffic off the public internet"
    read = read_request(text, "acme-robotics", use_model=True)
    assert [o["op"] for o in read["ops"]] == ["allow_cidr", "enable_private_link"]
    assert read["unhandled"] == []
    assert decide("acme-robotics", read)["verdict"] == "blocked"


def test_offline_tier_is_not_a_model_answer(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("echo", "offline", ""))
    assert read_request("Turn on SAML", "acme-robotics", use_model=True)["model"]["used"] is False


def test_fault_rolls_back_and_audit_detects_tampering():
    status, steps = rollout.simulate(inject_fault=True)
    assert status == "rolled back" and steps[-1]["stage"].startswith("roll back")
    log = []
    rollout.record(log, "a", "requested", "x")
    rollout.record(log, "b", "approved", "")
    assert rollout.verify(log)
    log[0]["detail"] = "y"
    assert not rollout.verify(log)
