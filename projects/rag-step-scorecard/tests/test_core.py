from rag_steps.cli import main
from rag_steps.data import DOCS, QUESTIONS
from rag_steps.pipeline import STEPS, VERSIONS, run
from rag_steps.scorecard import gate, percentile, scorecard


def test_every_question_points_at_a_document_that_states_the_fact():
    text = {d[0]: d[2].lower() for d in DOCS}
    for _, _, _, gold, fact in QUESTIONS:
        assert fact.lower() in text[gold]


def test_trace_has_one_span_per_step_and_names_the_first_failure():
    q28 = next(q for q in QUESTIONS if q[0] == "q28")
    r = run(VERSIONS["v1-prod"], q28)
    assert [s["step"] for s in r["spans"]] == list(STEPS)
    assert r["first_failed_step"] == "plan" and not r["passed"]
    assert run(VERSIONS["v3-tuned"], q28)["passed"]


def test_cheap_version_is_cheaper_and_blocked_by_step():
    g = gate("v2-cheap")
    assert g["cand"]["cost_per_1k_usd"] < g["base"]["cost_per_1k_usd"]
    assert g["decision"] == "block"
    assert any(r.startswith("generate:") for r in g["reasons"])


def test_tuned_version_ships():
    assert gate("v3-tuned")["decision"] == "ship"
    assert scorecard("v3-tuned")["end_to_end_pass_pct"] > scorecard("v1-prod")["end_to_end_pass_pct"]


def test_percentile_is_nearest_rank():
    assert percentile([4, 1, 3, 2], 50) == 2
    assert percentile([4, 1, 3, 2], 95) == 4


def test_cli_exit_code(capsys):
    assert main(["--candidate", "v2-cheap"]) == 1
    assert main(["--candidate", "v3-tuned"]) == 0
    assert "BLOCK" in capsys.readouterr().out
