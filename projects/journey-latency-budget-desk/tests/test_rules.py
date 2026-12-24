import pytest
from helpers import otlp, span

from budgetdesk import rules, sample
from budgetdesk.replay import Plan, replay
from budgetdesk.standards import load
from budgetdesk.traces import BadInput, parse

STANDARDS = """
journeys:
  - {name: Quick check, root: web/quick, promise_ms: 100, on_time_pct: 95, max_handover_pct: 3, max_cost_usd: 1}
  - {name: Long draft, root: web/long, promise_ms: 400, on_time_pct: 95, max_handover_pct: 3, max_cost_usd: 1}
steps:
  - {step: ai/read, budget_ms: 300, needs: []}
  - {step: rules/check, budget_ms: 50, needs: [ai/read]}
models:
  - {name: large, usd_per_m_input: 10, usd_per_m_output: 20, first_token_ms: 10, tokens_per_s: 1000}
  - {name: small, usd_per_m_input: 1, usd_per_m_output: 2, first_token_ms: 1, tokens_per_s: 9000}
quality:
  - task: ai/read
    model: small
    bar_pct: 95
    slices:
      - {name: typed, passed: 590, cases: 600}
      - {name: faxed, passed: 176, cases: 200}
  - task: ai/read
    model: large
    bar_pct: 95
    slices: [{name: typed, passed: 1, cases: 1}]
"""


def quick(i, stalled):
    t = f"q{i}"
    if stalled:
        return [span("r", "", "web/quick", 0, 240, trace=t),
                span("a", "r", "ai/read", 0, 200, failed=True, attempt=0, trace=t),
                span("b", "r", "ai/read", 200, 230, attempt=1, trace=t)]
    return [span("r", "", "web/quick", 0, 60, trace=t), span("a", "r", "ai/read", 0, 50, attempt=0, trace=t)]


def long(i):
    return [span("r", "", "web/long", 0, 160, trace=f"l{i}"),
            span("a", "r", "ai/read", 0, 150, attempt=0, trace=f"l{i}")]


@pytest.fixture(scope="module")
def case():
    spans = [s for i in range(100) for s in quick(i, i < 10)] + [s for i in range(100) for s in long(i)]
    return parse(otlp(*spans))[0], load(STANDARDS)


def by_name(result):
    return {j["name"]: j for j in result["journeys"]}


def test_how_many_late_requests_still_prove_the_promise():
    # 0.95^58 = 0.051 and 0.95^59 = 0.048; for 100 requests P(X<=1) = 0.037 and P(X<=2) = 0.118.
    assert [rules.allowed_late(n, 95) for n in (58, 59, 100)] == [-1, 0, 1]
    assert rules.allowed_late(20000, 95) > 900


def test_how_many_late_requests_mean_go_back():
    # Out of 100 at 5%: P(X>=9) = 0.063, P(X>=10) = 0.028.
    assert rules.rollback_at(100, 95) == 10


def test_today_the_quick_journey_is_late_while_the_step_is_inside_its_budget(case):
    out = rules.evaluate(*case, [])
    assert by_name(out)["Quick check"]["late"] == 10 and by_name(out)["Quick check"]["time"] == "misses"
    assert by_name(out)["Long draft"]["time"] == "holds"
    assert next(s for s in out["steps"] if s["step"] == "ai/read")["inside_budget"]
    assert out["verdict"] == "no"


def test_one_timeout_for_all_fixes_one_journey_and_breaks_the_other(case):
    shared = by_name(rules.evaluate(*case, [{"kind": "timeout", "step": "ai/read", "ms": 55}]))
    assert shared["Quick check"]["ok"]  # a stalled request now takes 55 + 30 + 10 = 95 of its 100 ms
    assert shared["Long draft"]["handover_pct"] == 100 and not shared["Long draft"]["ok"]


def test_a_timeout_for_one_journey_leaves_the_other_alone(case):
    out = rules.evaluate(*case, [{"kind": "timeout", "step": "ai/read", "ms": 55, "journey": "Quick check"}])
    assert by_name(out)["Quick check"]["late"] == 0
    assert by_name(out)["Long draft"]["handover_pct"] == 0
    assert out["verdict"] == "go"


def test_a_model_is_refused_on_its_weakest_slice_although_the_average_passes(case):
    out = rules.evaluate(*case, [{"kind": "model", "step": "ai/read", "model": "small"}])
    assert out["verdict"] == "refused"
    assert "faxed" in out["refusals"][0] and "95.8%" in out["refusals"][0]  # 766 of 800


def test_a_perfect_score_on_one_case_proves_nothing(case):
    assert "typed" in rules.evaluate(*case, [{"kind": "model", "step": "ai/read", "model": "large"}])["refusals"][0]


def test_starting_early_needs_a_written_dependency_list(case):
    traces, standards = case
    out = rules.evaluate(traces, standards, [{"kind": "early", "step": "web/quick"}])
    assert "written down" in out["refusals"][0]


def test_too_few_requests_never_prove_a_promise():
    traces = parse(otlp(*[s for i in range(58) for s in long(i)]))[0]
    j = by_name(rules.evaluate(traces, load(STANDARDS), []))["Long draft"]
    assert (j["late"], j["time"], j["ok"]) == (0, "unproven", False)


def test_budgets_add_up_to_no_more_than_the_promise():
    waits = [{"a": 10, "b": 20}, {"a": 20, "b": 30}, {"a": 30, "b": 40}, {"a": 90, "b": 10}]
    # Per rank a = 10,20,30,90 and b = 10,20,30,40. The third rank costs 60, the fourth 130.
    out = rules.split_budget(waits, 100)
    assert out["budgets"] == {"a": 30, "b": 30}
    assert out["inside_pct"] == 50  # the first two requests keep to both


def test_a_step_that_adds_no_wait_still_gets_a_limit_outside_the_total():
    waits = [{"a": 10}, {"a": 20}, {"a": 30, "b": 5}]
    own = [{"a": 10, "b": 10}, {"a": 20, "b": 20}, {"a": 30, "b": 60}]
    out = rules.split_budget(waits, 25, own)
    assert (out["budgets"], out["beside"], out["total"]) == ({"a": 20}, {"b": 20}, 20)


def test_the_promise_that_can_be_proven_today(case):
    # One late request is allowed in 100, so the 99th fastest counts: a stalled one, 240 ms.
    assert by_name(rules.evaluate(*case, []))["Quick check"]["provable_ms"] == pytest.approx(240)


def test_the_search_finds_the_timeout_for_one_journey_only(case):
    out = rules.search(*case)
    best = out["best"][0]["changes"]
    assert [(c["kind"], c["journey"]) for c in best] == [("timeout", "Quick check")]


def test_the_sample_needs_two_teams_and_neither_change_is_enough_alone():
    traces, standards = parse(sample.traces_text())[0], load(sample.standards_text())
    today = rules.evaluate(traces, standards, [])
    assert all(s["inside_budget"] for s in today["steps"])
    assert today["today"][0]["time"] == "misses"
    found = rules.search(traces, standards)
    assert not any(a["ok"] for a in found["alone"])
    assert found["best"][0]["teams"] == ["AI platform", "Order desk"]
    after = rules.evaluate(traces, standards, found["best"][0]["changes"])
    assert after["verdict"] == "go"
    assert all(t["late_inside"] == 0 for t in after["budget_totals"].values())


def test_own_time_is_right_when_a_later_step_was_moved_first():
    root = parse(otlp(span("r", "", "web/open", 0, 60), span("a", "r", "ai/read", 0, 30), span("b", "r", "b/y", 30, 50)))[0][0]
    # b now runs 0-20 beside a (0-30); the caller itself works only the last 10 ms.
    node = replay(root, Plan(early={"b/y"}))
    assert rules._own_by_step(node)["web/open"] == pytest.approx(10)


def test_a_promise_no_plan_can_keep_returns_the_closest_plan():
    text = sample.standards_text().replace("promise_ms: 8000", "promise_ms: 4000")
    found = rules.search(parse(sample.traces_text())[0], load(text))
    assert not found["best"] and found["closest"]["changes"] and found["closest"]["why"]


@pytest.mark.parametrize("change", [{"kind": "timeout", "step": "nope/x", "ms": 5}, {"kind": "timeout", "step": "ai/read"},
                                    {"kind": "timeout", "step": "ai/read", "ms": -1}, {"kind": "zap", "step": "ai/read"},
                                    {"kind": "timeout", "step": "ai/read", "ms": float("nan")}, "x",
                                    {"kind": "timeout", "step": "ai/read", "ms": 5, "journey": "Nope"},
                                    {"kind": "attempts", "step": "ai/read", "max": 0},
                                    {"kind": "model", "step": "ai/read", "model": "nope"}])
def test_a_change_that_makes_no_sense_is_named(case, change):
    with pytest.raises(BadInput):
        rules.evaluate(*case, [change])


def test_the_same_setting_twice_is_a_conflict(case):
    with pytest.raises(BadInput, match="twice"):
        rules.evaluate(*case, [{"kind": "timeout", "step": "ai/read", "ms": 5}, {"kind": "timeout", "step": "ai/read", "ms": 9}])


@pytest.mark.parametrize("text", ["", "a: [", "journeys: []", "journeys: 3", STANDARDS.replace("promise_ms: 100", "promise: 100"),
                                  STANDARDS.replace("promise_ms: 100", "promise_ms: .nan"),
                                  STANDARDS.replace("name: Long draft", "name: Quick check"),
                                  STANDARDS.replace("passed: 590", "passed: 700"),
                                  "a: &a [x, x]\nb: [*a, *a]"])
def test_a_wrong_standards_file_is_named(text):
    with pytest.raises(BadInput):
        load(text)


def test_a_missed_limit_counts_by_how_far_it_is_missed():
    base = {"why": ["x"], "late": 0, "allowed": 1, "n": 100, "handover_pct": 0, "max_handover_pct": 3, "cost": 0,
            "max_cost_usd": 1}
    assert rules.shortfall([base | {"late": 6}]) == pytest.approx(1.05)
    assert rules.shortfall([base | {"handover_pct": 100}]) == pytest.approx(1.97)
    assert rules.shortfall([base | {"cost": 1.5}]) == pytest.approx(1.5)


def test_the_numbers_in_the_readme():
    traces, standards = parse(sample.traces_text())[0], load(sample.standards_text())
    chat = "model-gateway/chat atlas-large"
    today = rules.evaluate(traces, standards, [])
    shown = today["examples"]["Clear to close check"]["95th percentile"]["before"]
    assert (today["today"][0]["late"], today["today"][0]["n"], round(shown["end"])) == (27, 320, 14127)
    assert [r["end"] - r["start"] for r in shown["rows"] if r["failed"]] == [9000]
    shared = rules.evaluate(traces, standards, [{"kind": "timeout", "step": chat, "ms": 2750}])["journeys"]
    assert (shared[0]["late"], shared[1]["handover_pct"]) == (13, 100)
    found = rules.search(traces, standards)
    assert (found["tested"], len(found["best"][0]["changes"]), len(found["best"][0]["teams"])) == (21, 2, 2)
    assert rules.evaluate(traces, standards, found["best"][0]["changes"])["journeys"][0]["late"] == 5
    assert {"Use atlas-small for extraction/read wire instructions",
            "Give up on model-gateway/chat atlas-large after 2.75 s, for every journey"} <= {
                c["label"] for c in today["choices"]}


def test_a_search_cut_short_says_so(case):
    out = rules.search(*case, budget=2)
    assert (out["tested"], out["cut_short"]) == (2, True)
    assert rules.search(*case, max_seconds=-1)["cut_short"]
