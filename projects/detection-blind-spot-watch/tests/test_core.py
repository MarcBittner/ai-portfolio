from fastapi.testclient import TestClient

from blindspot import data, gateway, pipeline, rules, tuning
from blindspot.api import app

SENT = data.day()


def view(repaired=frozenset()):
    parsed, dead = pipeline.deliver(SENT, set(repaired))
    return parsed, dead, pipeline.ledger(SENT, parsed, dead)


def test_ledger_balances_and_names_each_fault():
    _, _, book = view()
    assert all(r["sent"] == r["parsed"] + r["dead"] + r["missing"] for r in book)
    assert {(r["customer"], r["feed"]): r["fault"] for r in book if r["fault"]} == {v["feed"]: k for k, v in pipeline.FAULTS.items()}


def test_lost_events_hide_every_attack_until_repaired():
    parsed, _, book = view()
    assert not [a for a in rules.alerts(rules.RULES, parsed) if not a["false_positive"]]
    assert sum(c["state"] == "blind" for c in rules.coverage(rules.RULES, book)) == 3
    parsed, _, book = view(pipeline.FAULTS)
    assert len([a for a in rules.alerts(rules.RULES, parsed) if not a["false_positive"]]) == 3
    assert all(c["state"] == "covered" for c in rules.coverage(rules.RULES, book))


def test_gate_blocks_wide_exclusions_and_passes_the_narrow_one():
    parsed = view(pipeline.FAULTS)[0]
    got = {k: tuning.check(v["exclude"], rules.RULES, parsed)["pass"] for k, v in tuning.PRESETS.items()}
    assert got == {"by_name": False, "by_signer": False, "narrow": True}
    assert not tuning.check({"target": "lsass.exe"}, rules.RULES, parsed)["pass"]


def test_bad_model_proposal_is_shown_as_rejected(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": '{"process": "vaultsync.exe"}', "tier": "t", "label": "m"})
    out = tuning.propose(rules.RULES, view()[0])
    assert out["source"] == "rule template" and out["rejected"] and out["pass"]


def test_a_change_ships_only_after_gate_and_shadow():
    c, v = TestClient(app), {"visitor": "t"}
    assert c.post("/api/promote", json=v).status_code == 409
    assert c.post("/api/tune", json={**v, "preset": "by_name"}).json()["pass"] is False
    assert c.post("/api/shadow", json=v).status_code == 409
    assert c.post("/api/tune", json={**v, "preset": "narrow"}).json()["pass"] is True
    assert c.post("/api/promote", json=v).status_code == 409
    assert c.post("/api/shadow", json=v).status_code == 200
    assert c.post("/api/promote", json=v).json()["noise"] == 0
