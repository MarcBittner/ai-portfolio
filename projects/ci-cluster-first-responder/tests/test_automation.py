import pytest
import yaml

from firstresp import agent, automation, sim


def run_for(scenario, seed=0):
    return agent.investigate(sim.generate(scenario, seed), "t")


@pytest.mark.parametrize("scenario", [s for s in sim.SCENARIOS if s != "ambiguous"])
@pytest.mark.parametrize("seed", range(3))
def test_rule_is_valid_yaml_and_points_at_an_existing_runbook(scenario, seed):
    run = run_for(scenario, seed)
    auto = automation.build(run)
    assert automation.validate(run, auto) == []
    doc = yaml.safe_load(auto["alert_rule"])
    rule = doc["groups"][0]["rules"][0]
    assert rule["expr"] and rule["for"] and rule["annotations"]["runbook"].endswith(".md")


def test_ambiguous_incident_gets_a_runbook_but_no_rule():
    run = run_for("ambiguous")
    auto = automation.build(run)
    assert auto["alert_rule"] is None and "incident-commander" in auto["runbook_md"]
    assert automation.validate(run, auto) == []


def test_dependency_rule_routes_to_it_network():
    rule = yaml.safe_load(automation.build(run_for("dependency_failure"))["alert_rule"])["groups"][0]["rules"][0]
    assert rule["labels"]["team"] == "it-network" and "dns_lookup_p99_ms" in rule["expr"]


def test_false_alarm_rule_is_suppressed_by_the_maintenance_window():
    rule = yaml.safe_load(automation.build(run_for("false_alarm"))["alert_rule"])["groups"][0]["rules"][0]
    assert "unless on() maintenance_window_active" in rule["expr"]


def test_noisy_alert_rule_matches_the_tuned_proposal():
    run = run_for("noisy_alert")
    args = run.actions[0]["args"]
    rule = yaml.safe_load(automation.build(run)["alert_rule"])["groups"][0]["rules"][0]
    assert rule["for"] == f"{args['for_minutes']}m" and rule["expr"].endswith(f"> {args['threshold']}")


def test_recurrence_counts_history_for_the_same_alert():
    info = automation.recurrence(run_for("bad_deploy"))
    assert info["earlier_pages"] >= 2 and info["worth_automating"] and info["evidence"]


def test_validate_catches_a_broken_rule():
    run = run_for("bad_deploy")
    auto = automation.build(run)
    auto["alert_rule"] = auto["alert_rule"].replace("expr:", "exp:")
    assert automation.validate(run, auto)
