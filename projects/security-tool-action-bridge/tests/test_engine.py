import pytest

from action_bridge import agent
from action_bridge.engine import Bridge, Refused

LAPTOP, RUNNER, DC, KIOSK = "call-1", "call-2", "call-3", "call-4"
RIGHT, WRONG = "dev-pf4k7q2m", "dev-pf2a9x0c"


@pytest.fixture
def bridge(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return Bridge()


def refused(status, fn, *args):
    with pytest.raises(Refused) as err:
        fn(*args)
    assert err.value.status == status
    return err.value


def writes(bridge, call_id):
    return [e for e in bridge.call(call_id).log if e["method"] in ("POST", "PUT")]


def test_ambiguous_host_sends_nothing(bridge):
    refused(409, bridge.run, LAPTOP)
    assert writes(bridge, LAPTOP) == []


def test_name_matching_would_hit_the_wrong_laptop(bridge):
    assert bridge.view_call(LAPTOP)["name_match_guess"]["device"] == WRONG


def test_lease_at_alert_time_settles_it_although_the_other_laptop_held_the_address_before(bridge):
    bridge.agent_pick(LAPTOP)
    assert bridge.call(LAPTOP).target == RIGHT
    held = [r for d in bridge.devices.values() for r in d.records if r.ip == "10.20.4.71"]
    assert len(held) == 2


@pytest.mark.parametrize(("fault", "sent"), [("after", 1), ("before", 2)])
def test_timeout_is_unknown_and_read_back_leaves_exactly_one_job(bridge, fault, sent):
    bridge.pick(LAPTOP, RIGHT)
    refused(424, bridge.run, LAPTOP, fault)
    assert bridge.call(LAPTOP).status == "unknown"
    refused(409, bridge.run, LAPTOP, fault)
    bridge.read_back(LAPTOP)
    assert bridge.call(LAPTOP).status == "in force"
    assert len(writes(bridge, LAPTOP)) == sent
    assert len(bridge.consoles["harrier"].jobs) == 1


def test_a_blind_second_send_would_keep_the_host_cut_off_after_release(bridge):
    edr = bridge.consoles["harrier"]
    for _ in range(2):
        edr.handle("POST", "/v2/devices/contain", {"ids": ["h-8842"], "reference": "x"})
    edr.handle("POST", "/v2/devices/lift", {"ids": ["h-8842"], "reference": "y"})
    assert edr.handle("GET", "/v2/devices/h-8842", None)[1]["containment"] == "contained"


def test_release_after_recovery_really_releases(bridge):
    bridge.pick(LAPTOP, RIGHT)
    refused(424, bridge.run, LAPTOP, "after")
    bridge.read_back(LAPTOP)
    bridge.release(LAPTOP)
    assert bridge.call(LAPTOP).status == "released"
    assert bridge.consoles["harrier"].handle("GET", "/v2/devices/h-8842", None)[1]["containment"] == "normal"


def test_cloned_runner_needs_a_person_and_ok_is_not_proof(bridge):
    refused(409, bridge.run, RUNNER)
    refused(422, bridge.agent_pick, RUNNER)
    assert bridge.call(RUNNER).target is None
    bridge.pick(RUNNER, "dev-i-0c41d7")
    bridge.run(RUNNER)
    assert bridge.call(RUNNER).status == "accepted"
    bridge.read_back(RUNNER)
    assert bridge.call(RUNNER).status == "in force"
    refused(409, bridge.read_back, RUNNER)


def test_protected_system_waits_for_approval(bridge):
    refused(422, bridge.run, DC)
    assert writes(bridge, DC) == []
    bridge.approve(DC)
    bridge.run(DC)
    assert bridge.call(DC).status == "accepted"


def test_missing_tool_is_reported_and_not_replaced_by_a_weaker_action(bridge):
    err = refused(422, bridge.run, KIOSK)
    assert "lock" in err.message
    assert writes(bridge, KIOSK) == []


def test_pick_outside_the_candidates_is_refused(bridge):
    refused(422, bridge.pick, LAPTOP, "dev-dc01")
    refused(409, bridge.approve, LAPTOP)


@pytest.mark.parametrize(
    "reply",
    [
        lambda f: {"device": WRONG, "fact": f[WRONG, "last seen"]},
        lambda f: {"device": WRONG, "fact": f[RIGHT, "lease at alert"]},
        lambda f: {"device": "dev-dc01", "fact": f[RIGHT, "lease at alert"]},
        lambda f: {"device": RIGHT, "fact": f[RIGHT, "last seen"]},
        lambda f: ["nonsense"],
        lambda f: {"device": [], "fact": {}},
    ],
)
def test_model_answer_without_proof_is_rejected_and_the_rule_decides(bridge, monkeypatch, reply):
    facts = {(f["device"], f["kind"]): f["id"] for f in bridge.view_call(LAPTOP)["facts"]}
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(agent, "ask_model", lambda prompt: reply(facts))
    bridge.agent_pick(LAPTOP)
    assert bridge.call(LAPTOP).target == RIGHT
    assert bridge.call(LAPTOP).picked_by.startswith("Rule")
    assert "rejected" in bridge.call(LAPTOP).picked_by


def test_model_answer_with_proof_is_used(bridge, monkeypatch):
    facts = {(f["device"], f["kind"]): f["id"] for f in bridge.view_call(LAPTOP)["facts"]}
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")
    monkeypatch.setattr(agent, "ask_model", lambda prompt: {"device": RIGHT, "fact": facts[RIGHT, "lease at alert"]})
    bridge.agent_pick(LAPTOP)
    assert bridge.call(LAPTOP).picked_by.startswith("Model")


def test_model_down_falls_back_to_the_rule(bridge, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    bridge.agent_pick(LAPTOP)
    assert bridge.call(LAPTOP).target == RIGHT
    assert "no answer" in bridge.call(LAPTOP).picked_by


def test_the_first_run_of_each_sample_call_sends_nothing(bridge):
    for call_id in (LAPTOP, RUNNER, DC, KIOSK):
        with pytest.raises(Refused):
            bridge.run(call_id)
        assert bridge.call(call_id).log == []
