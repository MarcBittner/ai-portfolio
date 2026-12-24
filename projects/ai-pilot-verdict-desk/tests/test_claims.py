import json

from pilotdesk import claims
from pilotdesk.claims import by_rules, check

RESULT = {
    "time": {"fair": 5.0, "lo": 3.0, "hi": 7.0, "usual_minutes": 50.0}, "annual_cases_kept": 12_000,
    "hourly_rate": 60, "yearly_cost": 10_000,
    "overall": {"status": "within", "diff": 0.001, "ai_wrong": 4, "ai_reads": 200},
    "groups": [{"group": "Adults", "status": "within"}, {"group": "Under 21", "status": "worse"}],
}


def kinds(text):
    return [(c["kind"], c["value"]) for c in by_rules(text)]


def test_word_rules_read_common_claims():
    assert kinds("Nurses save 14 minutes a case.") == [("minutes", 14)]
    assert kinds("Review time fell from 38 to 24 minutes.") == [("minutes", 14)]
    assert kinds("Reviews are 31% faster.") == [("percent", 31)]
    assert kinds("We save 1,200 hours a month and $1.2 million a year.") == [("hours", 14_400), ("dollars", 1_200_000)]
    assert kinds("The tool is 98% accurate. Quality is unchanged. It works for every member group.") == [
        ("accuracy", 98), ("quality", None), ("groups", None)]
    assert kinds("Each week it saves 10 hours.") == [("hours", 520)]
    assert kinds("It saved 900 hours.") == [("undated", 900)]
    assert kinds("The team likes it. We met 3 times.") == []


def verdicts(text, chat=None):
    r = check(text, RESULT, chat=chat)
    return [c["verdict"] for c in r["claims"]], r


def test_claims_are_held_against_the_log():
    # 5 minutes x 12,000 cases = 1,000 hours, range 600 to 1,400, less $10,000 to run: $26,000 to $74,000.
    text = ("Saves 6 minutes a case. Saves 14 minutes a case. Saves 2 minutes a case. 10% faster. "
            "Saves 1,500 hours a year. Saves $70,000 a year. Quality is unchanged. It works for every member group.")
    assert verdicts(text)[0] == ["holds", "too_high", "cautious", "holds", "too_high", "holds", "contradicted", "contradicted"]


def test_good_quality_on_average_does_not_hide_an_unproven_group():
    groups = [{"group": "Adults", "status": "within"}, {"group": "Under 21", "status": "unsure"}]
    c = check("Quality is unchanged.", RESULT | {"groups": groups})["claims"][0]
    assert c["verdict"] == "not_shown" and "Under 21" in c["log_says"]
    c = check("Quality is unchanged.", RESULT | {"groups": groups[:1]})["claims"][0]
    assert c["verdict"] == "holds"


def test_no_fair_comparison_means_nothing_about_time_is_shown():
    r = check("Saves 6 minutes a case.", RESULT | {"time": RESULT["time"] | {"fair": None}})
    assert r["claims"][0]["verdict"] == "not_shown"


def reply(items):
    return lambda *_: (json.dumps({"claims": items}), "test model")


def test_the_model_adds_claims_but_cannot_invent_or_hide_any():
    text = "Our nurses reach the same answers as before. Saves 14 minutes a case."
    found, r = verdicts(text, reply([
        {"quote": "Our nurses reach the same answers as before", "kind": "quality"},
        {"quote": "Saves 40 minutes a case", "kind": "minutes", "value": 40},
        {"quote": "Saves 14 minutes a case", "kind": "dollars", "value": 14},
    ]))
    assert found == ["contradicted", "too_high"]
    assert r["claims"][0]["found_by"] == "model" and r["claims"][1]["found_by"] == "rules"
    assert r["reader"] == "model" and len(r["thrown_out"]) == 2


def test_a_broken_model_leaves_the_word_rules(monkeypatch):
    def down(*_):
        raise OSError("no route")

    for chat in (down, lambda *_: ("not json", "m"), lambda *_: ('{"claims": 3}', "m"), lambda *_: ("[1]", "m")):
        found, r = verdicts("Saves 14 minutes a case.", chat)
        assert found == ["too_high"] and r["reader"] == "rules" and r["problem"]
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert check("Saves 14 minutes a case.", RESULT)["reader"] == "rules"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert claims.check("Saves 14 minutes a case.", RESULT)["problem"]
