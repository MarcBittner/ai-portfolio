from truckentry.agent import Agent
from truckentry.rules import Rule
from truckentry.watch import six_weeks


def run(world, readings, url, check, name):
    return six_weeks(world, readings, Rule(check_per_100=check), Agent(url, name))


def test_the_changed_form_is_noticed_and_only_that_broker_stops(world, readings, client_system):
    report = run(world, readings, client_system, 5, "w")
    assert report["noticed"]["broker"] == "C"
    assert report["noticed"]["wrong_before"] >= 1
    assert {b for b, s in report["brokers"].items() if s["stopped"]} == {"C"}
    assert all(report["brokers"][b]["after_stop"] > 0 for b in "ABDEF")
    listed = [e["id"] for e in report["to_correct"]]
    changed = [r["id"] for r in world["stream"] if r["layout"] == "C_new"]
    assert listed and set(listed) <= set(changed) and report["noticed"]["id"] >= listed[0]


def test_less_checking_never_notices_sooner(world, readings, client_system):
    none = run(world, readings, client_system, 0, "x")["noticed"]
    much = run(world, readings, client_system, 20, "y")["noticed"]
    assert none["how"] == "broker figures"
    assert much["nth"] <= none["nth"]
    assert run(world, readings, client_system, 100, "z")["noticed"]["nth"] == 1


def test_resends_and_corrections_make_one_entry(world, readings, client_system):
    report = run(world, readings, client_system, 5, "r")
    assert report["system"]["resends"] == 4 and report["system"]["corrections"] == 3
    assert report["system"]["late"] > 0
    assert report["system"]["duplicates"] == 0
