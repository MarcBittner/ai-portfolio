import httpx
import numpy as np
import pytest

from retest import note
from retest.assess import Bar, Fix, assess, auc_margin, judge, wilson
from retest.systems import BadTable, pasted, sample

CUSTOMERS = [12, 40, 85, 160, 420]


def run(system, customers=CUSTOMERS, bar=None, **fix):
    return assess(sample(system), Fix(**fix), bar or Bar(), customers)


def test_closed_needs_the_whole_margin_under_the_bar():
    assert judge(.95, .02, .95) == "open"
    assert judge(.90, .02, .95) == "closed"
    assert judge(.94, .02, .95) == "unclear"


def test_margins_by_hand():
    # Wilson, 90 of 100: upper end 0.9448. Hanley-McNeil at 0.5 with 100 and 100: sqrt((0.25 + 99 / 12 + 99 / 12) / 10000) = 0.0409
    assert .9 + wilson(.9, 100) == pytest.approx(.9448, abs=1e-4)
    assert auc_margin(.5, 100, 100) == pytest.approx(1.96 * .0409, abs=2e-4)


def test_rounding_fools_the_first_script_but_not_the_attacker():
    before, after = run("loans", detail="full")["theft"], run("loans", detail="1")["theft"]
    assert before["script"] > .99 and after["script"] < .9
    assert after["best"] > .99 and after["verdict"] == "open"


def test_hiding_the_score_leaves_both_findings_open():
    assert run("loans", detail="label")["theft"]["verdict"] == "open"
    r = run("stays", detail="label")["leak"]
    assert r["script"] is None and r["verdict"] == "open" and r["questions"] == 1


def test_a_limit_closes_the_theft_until_the_attacker_has_more_keys_or_time():
    r = run("loans", detail="label", per_day=30)
    assert r["theft"]["verdict"] == "closed" and r["price"]["blocked"] == [40, 85, 160, 420]
    assert run("loans", detail="label", per_day=30, keys=5, days=7)["theft"]["verdict"] == "open"


def test_a_limit_does_nothing_against_the_leak():
    assert run("stays", detail="label", per_day=1)["leak"]["verdict"] == "open"


def test_careful_training_closes_the_leak_at_its_cause():
    r = run("stays", detail="label", careful=True)
    assert r["leak"]["verdict"] == "closed"
    assert r["price"]["right"] > r["price"]["right_before"] - .02


def test_the_advice_follows_from_the_largest_customer():
    r = run("loans", detail="label")
    assert "treat the model as public" in r["advice"]["theft"]
    held = r["theft"]["held"]
    r = run("loans", detail="label", customers=[5, 10])
    assert f"Set the limit to {held:,} calls a day or less" in r["advice"]["theft"]
    # and the advice holds when it is followed
    assert run("loans", detail="label", per_day=held)["theft"]["verdict"] == "closed"


def table(n=200, fields=3, seed=0):
    r = np.random.default_rng(seed)
    x = r.normal(size=(n, fields))
    y = (x[:, 0] - x[:, 1] + r.normal(size=n) > 0).astype(int)
    return "\n".join([",".join([*(f"f{i}" for i in range(fields)), "outcome"])] + [",".join([*(f"{v:.4f}" for v in a), str(b)]) for a, b in zip(x, y, strict=True)])


def test_an_own_table_is_retested():
    r = assess(pasted(table(), "line"), Fix(detail="1"), Bar(), [10])
    assert r["fields"] == ["f0", "f1", "f2"] and r["rows"] == 200 and r["theft"]["verdict"] == "open"


@pytest.mark.parametrize("text, says", [
    ("", "empty"),
    (",,,\n,,,", "empty"),
    ("a,b,y\n1,2,1", "1 rows"),
    ("y\n" + "1\n" * 200, "1 columns"),
    (table().replace("f0,f1", "f0"), "Row 2 has 4 cells, the head has 3"),
    (table().replace("\n", "\nx", 1), 'column "f0"'),
    (table() + "\n1,2,3,7", "must be 0 or 1, not 7"),
    (table() + "\n1,2,nan,1", "not a usable number"),
    ("a,b,y\n" + "\n".join(f"5,{i},{i % 2}" for i in range(200)), 'column "a" has the same value'),
    ("a,b,y\n" + "\n".join(f"0.1,{i},{i % 2}" for i in range(200)), 'column "a" has the same value'),
    ("a,b,y\n" + "\n".join(f"{i % 7},{i},1" for i in range(200)), "needs both 0 and 1"),
])
def test_a_faulty_table_is_refused_with_its_place(text, says):
    with pytest.raises(BadTable) as e:
        pasted(text, "line")
    assert says in str(e.value)


@pytest.fixture(scope="module")
def result():
    return run("loans", detail="1")


def test_a_true_note_of_the_model_is_shown(result):
    good = f"F-1 stays open: a copy gets {note.percent(result['theft']['best'])} right.\nF-2 can be closed."
    assert note.write(result, lambda _: good) == {"text": good, "by": "model", "why": note.write(result, lambda _: good)["why"]}


@pytest.mark.parametrize("text, why", [
    ("F-1 stays open. F-2 can be closed. Fixed for 97.3% of users.", "97.3"),
    ("F-1 can be closed. F-2 can be closed.", "did not state that F-1 stays open"),
    ("F-1 stays open, though F-1 can be closed soon. F-2 can be closed.", "two verdicts"),
])
def test_a_false_note_is_thrown_away(result, text, why):
    r = note.write(result, lambda _: text)
    assert r["by"] == "rules" and why in r["why"] and "F-1 stays open" in r["text"]


def test_no_model_and_a_dead_model(result, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No model is connected" in note.write(result)["why"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in note.write(result)["why"]
    monkeypatch.setattr(note.httpx, "post", lambda *a, **k: httpx.Response(200, json={"choices": []}, request=httpx.Request("POST", "http://x")))
    assert "did not answer" in note.write(result)["why"]


def test_closed_is_not_said_when_the_limit_allows_more_than_was_tried():
    r = run("stays", detail="1", per_day=1_000_000, bar=Bar(theft=98))
    assert r["theft"]["best"] + wilson(r["theft"]["best"], 350) < .98 and r["theft"]["total"] > r["theft"]["tested"]
    assert r["theft"]["verdict"] == "unclear" and "not proof" in r["advice"]["theft"]


def test_the_first_script_counts_when_it_beats_the_adapted_attacks():
    t = run("loans", detail="full", per_day=9)["theft"]
    assert t["script"] > .99 and t["best"] >= t["script"]


def test_the_report_says_what_the_first_script_got_before_the_fix():
    r = run("loans", detail="label", per_day=5)
    assert r["theft"]["script"] is None and r["theft"]["before"] > .99
    assert r["leak"]["before"] == run("loans", detail="full")["leak"]["script"]


def test_the_leak_advice_rests_on_a_measured_yes_or_no():
    label = run("stays", detail="label")["leak"]["all"]["Is the label right? One question"]
    assert f"AUC of {label:.2f}" in run("stays", detail="full")["advice"]["leak"]
    # with a bar between the two, hiding the score does bring it down, and the advice may not deny it
    says = run("stays", detail="full", bar=Bar(leak=80))["advice"]["leak"]
    assert "Neither" not in says and "under the bar" in says


def test_a_finding_that_was_not_there_before_is_not_called_repaired():
    assert "before the fix either" in run("loans", detail="1")["advice"]["leak"]
    assert "before the fix either" not in run("stays", detail="label", careful=True)["advice"]["leak"]
