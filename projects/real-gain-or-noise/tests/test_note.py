import httpx
import pytest

from gaincheck import note

F = {"decision": "Pilot: Single call, with a person checking", "pick": "Single call", "right_percent": 91.4, "right_low": 86.9,
     "right_high": 95.8, "test_cases": 135, "critical_mistakes": 0, "euro_per_case": .66,
     "not_yet_proven": ["0 critical in 135, limit 2%, could be as many as 2.7%"], "more_clean_cases_needed": 48,
     "best_raw_score": {"name": "Agent 2", "raw_percent": 97.7, "checked_percent": 89.4,
                        "dropped_runs": 33, "why_not": "Too slow."}}
GOOD = ("Single call got 91.4% of 135 cases right. Agent 2 looked better at 97.7%, but 33 runs gave no answer. A person checks "
        "each decision until 48 more cases pass.")


def test_a_true_note_is_used():
    assert note.write(F, lambda f: GOOD)["by"] == "model"


@pytest.mark.parametrize("bad,says", [
    (GOOD.replace("91.4", "94"), "94"),
    (GOOD.replace("48", "fifteen"), "15"),
    (GOOD.replace("Single call", "The winner"), "picked"),
    (GOOD + " It is guaranteed to work.", "guaranteed"),
    ("Single call.", "words"),
])
def test_a_false_or_empty_note_is_replaced_and_the_reason_is_shown(bad, says):
    r = note.write(F, lambda f: bad)
    assert r["by"] == "rules"
    assert says in r["why"]


@pytest.mark.parametrize("error", [httpx.ConnectError("x"), httpx.ReadTimeout("x"), KeyError("choices"), RuntimeError("busy")])
def test_model_gone_falls_back(error):
    def ask(f):
        raise error
    r = note.write(F, ask)
    assert r["by"] == "rules" and "did not answer" in r["why"]


def test_the_rule_note_passes_its_own_checks():
    assert all(c["ok"] for c in note.check(note.plain(F), F))
