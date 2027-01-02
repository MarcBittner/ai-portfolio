import copy

import pytest

from doorcheck import data, rules

EXPORTS = data.load()


def by(name, result):
    return next(a for upn, a in result["accounts"].items() if upn.startswith(name))


def policy(exports, name):
    return next(p for p in exports["policies"]["value"] if p["displayName"] == name)


def test_set_up_is_not_asked_for():
    manager = by("ines.varga", rules.run(EXPORTS, "everyone"))
    assert manager["registered"] and manager["stranger"] == "yes"


def test_asked_for_is_not_closed_until_setup_is_restricted():
    assert by("ana.ruiz", rules.run(EXPORTS, "everyone"))["stranger"] == "yes"
    assert by("ana.ruiz", rules.run(EXPORTS, "site"))["stranger"] == "no"


def test_report_only_and_disabled_stop_nobody():
    today = rules.run(EXPORTS, "everyone")["today"]
    assert today["lena.ost@bought.example"] == "yes"


def test_old_program_gets_in_when_rule_covers_modern_only():
    changed = copy.deepcopy(EXPORTS)
    policy(changed, "Second step for all staff")["conditions"]["clientAppTypes"] = [
        "browser", "mobileAppsAndDesktopClients"]
    assert by("lena.ost", rules.run(changed, "everyone"))["stranger"] == "yes"


def test_rule_kind_the_exports_cannot_judge_is_not_known():
    assert by("nadia.roth", rules.run(EXPORTS, "everyone"))["user"] == "unknown"


def test_same_name_stays_two_accounts():
    result = rules.run(EXPORTS, "site")
    both = [a for a in result["accounts"].values() if a["name"] == "Chris Moon"]
    assert sorted(a["user"] for a in both) == ["no", "yes"]


@pytest.mark.parametrize("choice", ["everyone", "site", "ready"])
def test_rows_are_at_most_nine_and_name_unknowns(choice):
    result = rules.run(EXPORTS, choice)
    assert len(result["rows"]) <= 9
    assert any(r["kind"] == "unknown" for r in result["rows"])
    listed = {a["upn"] for r in result["rows"] for a in r["accounts"]}
    for upn, a in result["accounts"].items():
        if a["enabled"] and (a["stranger"] != "no" or a["user"] != "yes") and not a["intended"]:
            assert upn in listed, upn


def test_each_choice_is_worse_than_another_somewhere():
    counts = {c: rules.run(EXPORTS, c)["counts"] for c in rules.CHOICES}
    keys = ("open_monday", "outside_people", "outside_machines")
    for choice, mine in counts.items():
        assert any(mine[k] > other[k] for other in counts.values() for k in keys), choice


def test_fair_comparison_counts_come_from_the_run():
    result = rules.run(EXPORTS, "everyone")
    ready = result["ready"]
    assert 0 < ready["still_open"] < ready["called_ready"]


def test_approval_is_tied_to_choice_and_exports():
    checked = rules.run(EXPORTS, "site")
    approved = rules.approve(EXPORTS, "site", checked["fingerprint"])
    assert approved["fingerprint"] == checked["fingerprint"]
    with pytest.raises(rules.Refused):
        rules.approve(EXPORTS, "everyone", checked["fingerprint"])
    changed = copy.deepcopy(EXPORTS)
    changed["registration"]["value"][0]["isMfaCapable"] = False
    with pytest.raises(rules.Refused):
        rules.approve(changed, "site", checked["fingerprint"])


def test_approval_refused_when_no_administrator_gets_in_then_recovers():
    locked = copy.deepcopy(EXPORTS)
    policy(locked, "Second step for all staff")["grantControls"]["builtInControls"] = ["block"]
    policy(locked, "Emergency accounts sign in with a key")["grantControls"] = {
        "operator": "OR", "builtInControls": ["block"]}
    checked = rules.run(locked, "everyone")
    with pytest.raises(rules.Refused, match="administrator"):
        rules.approve(locked, "everyone", checked["fingerprint"])
    again = rules.run(EXPORTS, "everyone")
    assert rules.approve(EXPORTS, "everyone", again["fingerprint"])["text"]


def test_handed_out_rules_are_report_only_and_say_what_that_misses():
    checked = rules.run(EXPORTS, "site")
    approved = rules.approve(EXPORTS, "site", checked["fingerprint"])
    policies = approved["rules"]
    assert policies and all(p["state"] == "enabledForReportingButNotEnforced" for p in policies)
    setup = next(p for p in policies if p["conditions"]["applications"]["includeUserActions"])
    assert "report-only" in approved["notes"][setup["displayName"]].lower()
    assert "Total" in approved["text"]
