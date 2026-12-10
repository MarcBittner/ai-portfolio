from reviewgate import llm
from reviewgate.data import CASES, CLIENTS
from reviewgate.gate import evaluate, score
from reviewgate.review import BASELINE, review


def test_production_misses_nothing_but_over_flags():
    s = score(BASELINE)
    assert s["recall"] == 1.0
    assert s["precision"] < 1.0


def test_labels_only_use_the_clients_rules():
    for case in CASES:
        assert set(case["labels"]) <= set(CLIENTS[case["client"]]["rules"]), case["id"]


def test_better_average_is_still_blocked_by_one_client():
    g = evaluate("prompt-13")
    assert g["overall"]["after"]["precision"] > g["overall"]["before"]["precision"]
    assert not g["ship"]
    assert [c["client"] for c in g["clients"] if not c["passed"]] == ["calder"]
    calder = next(c for c in g["clients"] if c["client"] == "calder")
    assert {m["case"] for m in calder["new_misses"]} == {"C1", "C3"}


def test_narrow_fix_ships():
    assert evaluate("prompt-14")["ship"]


def test_cheaper_provider_is_blocked_by_data_rules():
    g = evaluate("prompt-14-shared")
    failed = [c for c in g["clients"] if not c["passed"]]
    assert [c["client"] for c in failed] == ["calder"]
    assert "provider" in failed[0]["reasons"][0]


def test_disclaimer_does_not_replace_net_figure():
    text = next(c["text"] for c in CASES if c["id"] == "C1")
    assert [f["rule"] for f in review(text, "calder", "prompt-14")] == ["NET"]
    assert review(text, "calder", "prompt-13") == []


def test_model_findings_need_a_real_quote_and_an_applicable_rule():
    text = "Fund III delivered a 24.6% gross IRR."
    out = llm.parse("NET | 24.6% gross IRR\nGUARANTEE | will double your money\nPERIODS | 24.6% gross IRR",
                    text, "calder")
    assert [f["rule"] for f in out["findings"]] == ["NET"]
    assert [d["reason"] for d in out["discarded"]] == ["quote is not in the document", "not a rule for this client"]


def test_unformatted_model_answer_is_not_used():
    assert not llm.parse("I think this looks fine.", "Some text here.", "calder")["readable"]
    assert llm.parse("NONE", "Some text here.", "calder")["readable"]


def test_model_gets_only_judgement_rules_without_the_boilerplate_disclaimer():
    messages = llm.build_messages("We earned 9% gross. Past performance does not guarantee future results.", "calder")
    assert messages[-1]["content"].endswith("Text: We earned 9% gross.")
    assert "HYPOTHETICAL" not in messages[-1]["content"]
