import copy

import pytest

from loginrules import evening, handover, judge
from loginrules.data import load

INCIDENTS = load("incidents.json")


def verdict(incident, rule, policy=None):
    v = judge.judge(incident, policy or judge.policy(rule))
    return [v["verdict"]] + ([v["earliest"], v["latest"]] if v["verdict"] == "cut" else [])


@pytest.mark.parametrize("rule", judge.RULES)
@pytest.mark.parametrize("incident", INCIDENTS, ids=lambda i: str(i["id"]))
def test_the_96_answers_written_by_hand(incident, rule):
    assert verdict(incident, rule) == incident["want"][rule]


@pytest.mark.parametrize("incident", [i for i in INCIDENTS if "handover" in i], ids=lambda i: str(i["id"]))
def test_the_8_handovers_with_a_trap(incident):
    h = handover.judge(incident["handover"])
    assert [h["result"], h["fault"], h["minutes"]] == incident["handover"]["want"]


def test_a_policy_that_still_accepts_the_phone_prompt_stops_nothing():
    weak = copy.deepcopy(judge.policy("key"))
    weak["grantControls"] = {"operator": "OR", "builtInControls": ["mfa"]}
    assert verdict(INCIDENTS[0], "key", weak) == ["nothing"]


def test_the_risk_found_later_is_never_used_for_the_sign_in():
    evening = copy.deepcopy(INCIDENTS[0])
    v = judge.judge(evening, judge.policy("risk"))
    assert v["verdict"] == "cut" and v["earliest"] > evening["signin"]


def test_every_policy_is_report_only_and_leaves_out_both_emergency_accounts():
    for rule in judge.RULES:
        p = judge.policy(rule)
        assert p["state"] == "enabledForReportingButNotEnforced"
        if rule != "seal":
            assert set(p["conditions"]["users"]["excludeUsers"]) == set(judge.EMERGENCY_ACCOUNTS)


def test_missing_answer_on_a_call_is_not_guessed():
    h = copy.deepcopy(INCIDENTS[4]["handover"])
    del h["calls"][0]["answered"]
    out = handover.judge(h)
    assert out["result"] == "unknown" and "answered" in out["missing"]


def test_the_partner_used_our_current_list_so_the_miss_is_theirs_and_an_old_one_of_ours_makes_it_ours():
    h = copy.deepcopy(INCIDENTS[11]["handover"])
    assert handover.judge(h)["fault"] == "ours"
    h["list_used"] = "2026-11-02"
    assert handover.judge(h)["fault"] == "partner"


def test_times_that_do_not_fit_are_not_guessed():
    odd = copy.deepcopy(INCIDENTS[1])
    odd["end"] = "15:00"
    v = judge.judge(odd, judge.policy("risk"))
    assert v["verdict"] == "unknown" and "fit" in v["why"]


def test_the_risk_written_back_onto_the_sign_in_row_is_ignored():
    record = load("record.json")
    assert record["SigninLogs"][0]["RiskLevelAggregated"] == "high"
    assert evening.as_incident(record)["risk"] == "17:31" != evening.as_incident(record)["signin"]
