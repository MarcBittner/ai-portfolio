from dataclasses import replace

import pytest

from rehearsal import run
from rehearsal.provider import Faults
from rehearsal.relay import Options

ALL = FULL = Options(same_key=True, once_forward=True, signed_only=True, cancel_first=True, honour_wait=True)
CALM = Faults(timeouts=0, repeats=0, disorder=0, lost=0, no_data=0, per_second=1000)


def ev(at, who, what, **more):
    return {"at": at, "who": who, "what": what, **more}


RICH = [ev(0, "you", "send", channel="rich"), ev(0, "provider", "accepted", message="R-1", channel="rich")]
SMS = [ev(30, "you", "fallback", why="no delivery receipt", status="sent"), ev(30, "provider", "accepted", message="S-2", channel="sms")]


def phone(at, message):
    return ev(at, "phone", "arrived", message=message, channel="rich" if message[0] == "R" else "sms")


@pytest.mark.parametrize("trace, outcome, cause", [
    ([*RICH, phone(5, "R-1")], "ok", None),
    ([*RICH, phone(5, "R-1"), *SMS, phone(35, "S-2")], "twice", "receipt"),
    ([*RICH, *SMS, phone(35, "S-2"), phone(80, "R-1")], "twice", "crossed"),
    ([*RICH, phone(5, "R-1"), ev(6, "you", "status", status="delivered"), ev(9, "you", "status", status="sent"), *SMS, phone(35, "S-2")], "twice", "backwards"),
    ([*RICH, ev(30, "provider", "cancel answer", state="cancelled"), *SMS, phone(35, "S-2"), phone(80, "R-1")], "twice", "cancel failed"),
    ([*RICH, phone(4, "R-1"), ev(10, "you", "timeout"), ev(12, "provider", "accepted", message="R-3", channel="rich"), phone(15, "R-3")], "twice", "retry"),
    ([*RICH, SMS[0], SMS[1], SMS[0], ev(33, "provider", "accepted", message="S-3", channel="sms"), phone(35, "S-2"), phone(38, "S-3")], "twice", "repeat"),
    ([RICH[0], ev(4, "you", "gave up", code=429)], "nothing", "gave up"),
    ([*RICH, ev(5, "stranger", "forged callback", status="delivered")], "nothing", "forged"),
    ([*RICH, ev(5, "provider", "callback", status="failed", message="R-1"), *SMS, ev(40, "provider", "callback", status="failed", message="S-2")], "unreachable", "unreachable"),
    ([*RICH, *SMS, {**phone(121, "S-2"), "held": "off"}], "late", "phone off"),
    ([*RICH, {**phone(130, "R-1"), "held": "no data"}], "late", "waited"),
    ([RICH[0], {**RICH[1], "at": 121}, phone(125, "R-1")], "late", "queue"),
    ([*RICH, {**SMS[0], "why": "every try failed"}, SMS[1], phone(35, "S-2"), phone(80, "R-1")], "twice", "last try"),
    ([*RICH, {**SMS[0], "at": 118}, {**SMS[1], "at": 118}, phone(123, "S-2")], "late", "waited"),
    ([*RICH, phone(120, "R-1")], "ok", None),
])
def test_what_a_customer_got_and_why(trace, outcome, cause):
    r = run.judge(trace)
    assert (r["outcome"], r["cause"]) == (outcome, cause)


def test_as_built_it_may_not_go_live_and_with_every_fix_only_the_wait_is_left():
    built = run.rehearse(Options(), Faults())
    assert not built["go"]
    assert {c["cause"] for c in built["causes"]} >= {"crossed", "receipt", "backwards", "retry", "gave up", "unreachable"}
    fixed = run.rehearse(ALL, Faults())
    assert not fixed["go"]
    assert {c["cause"] for c in fixed["causes"]} == {"cancel failed", "phone off", "unreachable"}
    assert [w["wait"] for w in run.waits(ALL, Faults()) if w["go"]] == [90, 105]
    assert run.rehearse(replace(ALL, fallback_after=90), Faults())["go"]


@pytest.mark.parametrize("option, causes", [
    ("same_key", {"retry"}), ("once_forward", {"repeat", "backwards"}), ("signed_only", {"forged"}), ("cancel_first", {"receipt", "crossed"}), ("honour_wait", {"gave up"})])
def test_each_safeguard_removes_its_own_cause_and_without_it_the_cause_is_back(option, causes):
    """Taken one at a time out of the full set, so that no other fault can hide the effect."""
    # Cancelling first asks the provider for the state, which covers up a status that went backwards.
    ALL = replace(FULL, cancel_first=False) if option == "once_forward" else FULL
    with_all = {c["cause"] for c in run.rehearse(ALL, Faults())["causes"]}
    without = {c["cause"] for c in run.rehearse(replace(ALL, **{option: False}), Faults())["causes"]}
    assert not with_all & causes
    assert without & causes


def test_without_faults_only_switched_off_phones_get_two_and_the_same_settings_give_the_same_result():
    r = run.rehearse(ALL, CALM)
    assert {c["cause"] for c in r["causes"]} == {"cancel failed", "phone off", "unreachable"} and r["count"]["nothing"] == 0
    assert all(run.Provider(CALM, None, None, "").phone(ref)["kind"] == "off" for c in r["causes"] if c["cause"] == "cancel failed" for ref in c["refs"])
    assert run.rehearse(Options(), Faults()) == run.rehearse(Options(), Faults())


def test_every_customer_is_in_exactly_one_group_and_no_case_is_unexplained():
    r = run.rehearse(Options(), Faults())
    assert sum(r["count"].values()) == r["orders"] == 400
    assert sum(len(c["refs"]) for c in r["causes"]) == 400 - r["count"]["ok"]
    for options in (Options(), ALL):
        for f in (Faults(), Faults(timeouts=60, repeats=60, disorder=60, lost=60, no_data=60, per_second=5), CALM):
            assert "other" not in {c["cause"] for c in run.rehearse(options, f)["causes"]}


@pytest.mark.parametrize("wait", [5, 30, 180])
@pytest.mark.parametrize("faults", [Faults(), Faults(20, 40, 40, 30, 40, 20)])
def test_no_cause_contradicts_the_phone_or_blames_a_fix_that_is_on(wait, faults):
    for n in range(32):
        on = [bool(n >> i & 1) for i in range(5)]
        r = run.rehearse(Options(*on, wait), faults)
        kind = {ref: run.Provider(faults, None, None, "").phone(ref)["kind"] for ref in r["cases"]}
        for c in r["causes"]:
            assert c["cause"] != "other"
            if c["cause"] == "phone off":
                assert {kind[ref] for ref in c["refs"]} == {"off"}
            if c["fix"] in ("same_key", "once_forward", "cancel_first", "signed_only"):
                assert not r["options"][c["fix"]], (c["cause"], c["refs"][0])


def test_the_limits_decide():
    strict = run.rehearse(replace(ALL, fallback_after=90), Faults(), {"twice": 0, "nothing": 0, "late": 1.5})
    assert not strict["go"] and [c["id"] for c in strict["checks"] if not c["ok"]] == ["twice"]


def test_seven_other_sets_of_customers_with_every_fix_and_90_s():
    late = []
    for first in range(2000, 9000, 1000):
        logs = run.simulate(replace(ALL, fallback_after=90), Faults(), first=first)
        s = run.score({ref: run.judge(e) for ref, e in logs.items()}, run.TARGETS)
        assert s["count"]["twice"] <= 6 and s["count"]["nothing"] == 0
        late.append(s["count"]["late"])
        assert s["go"] == (late[-1] <= 6)
    assert sorted(late) == [5, 5, 5, 6, 6, 6, 7]


def test_the_guided_path():
    def counts(o):
        c = run.rehearse(o, Faults())["count"]
        return c["twice"], c["nothing"], c["late"]
    assert counts(Options()) == (101, 13, 0)
    assert counts(ALL) == (12, 0, 4)
    assert counts(replace(ALL, fallback_after=90)) == (6, 0, 4)
