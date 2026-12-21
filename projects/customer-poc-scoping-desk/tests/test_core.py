from pocdesk import evaluate, llm
from pocdesk.charter import capacity_days, charter, sized_kernels
from pocdesk.discover import discover
from pocdesk.samples import SAMPLES
from pocdesk.tradestudy import study


def _run(i):
    d = discover(SAMPLES[i]["text"])
    return d, study(d)


def test_radar_discovery_finds_facts_with_quotes():
    d, _ = _run(0)
    assert d["facts"]["source"]["value"] == "matlab" and d["facts"]["timeline"]["value"] == 10
    assert {c["kind"] for c in d["constraints"]} >= {"hard real-time", "no hosted services", "numerical fidelity"}
    assert all(f["quote"] in SAMPLES[0]["text"] for f in d["facts"].values())


def test_hard_constraints_remove_options_before_scoring():
    _, ts = _run(0)
    gone = {c["id"]: c["eliminated"] for c in ts["candidates"] if c["eliminated"]}
    assert set(gone) == {"B", "C"} and "hosted" in gone["C"] and ts["winner"] == "A"


def test_unsupported_language_makes_a_spike_not_a_guess():
    _, ts = _run(1)
    assert ts["winner_unproven"] is True
    assert any("ada" in s["question"] for s in ts["spikes"])


def test_thin_notes_become_questions():
    d, _ = _run(2)
    assert len(d["open_questions"]) >= 6 and d["constraints"] == []


def test_charter_cuts_scope_to_capacity():
    assert capacity_days(10) == 80 and sized_kernels(10, 8) == 6
    assert sized_kernels(2, 8) == 0 and sized_kernels(4, 8) == 4
    d, ts = _run(0)
    c = charter(d, ts)
    assert c["kernels"] == 6 and c["days_planned"] <= c["days_capacity"]
    d["facts"]["timeline"]["value"] = 4
    short = charter(d, ts)
    assert short["kernels"] < 6 and "scope is cut" in short["scope_note"]


def test_charter_rejects_an_eliminated_pick():
    d, ts = _run(0)
    assert "eliminated" in charter(d, ts, "C")["error"]


def test_eval_gate():
    assert evaluate.run()["gate_pass"] is True


def test_model_questions_need_a_quote_from_the_notes():
    notes = SAMPLES[0]["text"]
    good = {"question": "Is 5 ms per frame measured end to end?", "quote": "hard real-time limit of 5 ms per frame"}
    bad = {"question": "Is the budget 900 dollars?", "quote": "budget of 900 dollars"}
    dup = {"question": "What hardware does the result have to run on?", "quote": "Jetson-class embedded GPU"}
    ok, rej = llm.merge_questions({"questions": [good, bad, dup]}, notes, ["What hardware does the result have to run on?"])
    assert [q["question"] for q in ok] == [good["question"]] and len(rej) == 2


def test_summary_rejected_when_it_invents_a_number():
    f = {"winner": "A", "margin_points": 6.7, "close_call": False, "winner_unproven": False, "spikes": 4, "open_questions": 1, "ranking": ["A"]}
    assert "Option A leads" in llm.template(f)
    assert llm._numbers("margin 6.7 and 4 spikes") <= llm._numbers(str(f))
    assert not llm._numbers("margin 99 points") <= llm._numbers(str(f))
