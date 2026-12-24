"""Every expected number here was worked out on paper from the start and end times."""
import pytest
from helpers import otlp, span

from budgetdesk.replay import Plan, critical_path, replay
from budgetdesk.traces import parse


def one(*spans):
    traces, skipped = parse(otlp(*spans))
    assert not skipped, skipped
    return traces[0]


def waits(node):
    out = {}
    for step, start, end, _ in critical_path(node):
        out[step] = out.get(step, 0) + end - start
    return {k: pytest.approx(v) for k, v in out.items() if v}


def test_waiting_time_is_split_between_the_caller_and_its_calls():
    root = one(span("r", "", "web/open", 0, 100), span("a", "r", "a/x", 10, 40), span("b", "r", "b/y", 50, 90))
    assert waits(replay(root, Plan())) == {"web/open": 30, "a/x": 30, "b/y": 40}


def test_a_call_hidden_behind_a_slower_one_only_counts_where_it_was_waited_for():
    root = one(span("r", "", "web/open", 0, 100), span("a", "r", "a/x", 10, 60), span("b", "r", "b/y", 20, 90))
    assert waits(replay(root, Plan())) == {"web/open": 20, "a/x": 10, "b/y": 70}


def test_no_change_replays_every_request_to_the_recorded_time():
    root = one(span("r", "", "web/open", 0, 100), span("a", "r", "a/x", 10, 60), span("b", "r", "b/y", 20, 90),
               span("c", "b", "c/z", 30, 50), span("d", "r", "d/w", 65, 95))
    assert replay(root, Plan()).end == pytest.approx(100)


def test_work_that_outlives_the_request_is_not_waited_for():
    root = one(span("r", "", "web/open", 0, 50), span("a", "r", "audit/publish", 20, 400))
    assert waits(replay(root, Plan())) == {"web/open": 50}


ORDER = [span("r", "", "web/open", 0, 75), span("d", "r", "docs/find", 0, 10), span("e", "r", "ai/read", 10, 40),
         span("q", "r", "rules/check", 40, 60), span("n", "r", "note/write", 60, 70)]


def test_a_step_started_early_waits_only_for_what_it_needs():
    # rules runs 10-30 beside ai (10-40); the note then starts at 40, ends at 50, and 5 ms of wrap-up remain.
    out = replay(one(*ORDER), Plan(early={"rules/check"}, needs={"rules/check": ["docs/find"]}))
    assert out.end == pytest.approx(55)


def test_a_step_needing_the_slow_one_gains_nothing():
    out = replay(one(*ORDER), Plan(early={"rules/check"}, needs={"rules/check": ["ai/read"]}))
    assert out.end == pytest.approx(75)


STALL = [span("r", "", "web/open", 0, 125), span("a", "r", "ai/read", 0, 90, failed=True, attempt=0),
         span("b", "r", "ai/read", 100, 120, attempt=1)]


def test_a_shorter_timeout_ends_the_stall_and_keeps_the_recorded_retry():
    out = replay(one(*STALL), Plan(timeouts={"ai/read": 30}))
    assert (out.end, out.failed) == (pytest.approx(65), False)


def test_dropping_the_retry_hands_the_request_to_a_person():
    out = replay(one(*STALL), Plan(attempts={"ai/read": 1}))
    assert (out.end, out.failed) == (pytest.approx(95), True)


def test_a_timeout_that_cuts_a_good_answer_hands_over_and_skips_what_needed_it():
    root = one(span("r", "", "web/open", 0, 75), span("a", "r", "ai/read", 0, 50, attempt=0),
               span("p", "r", "pay/check", 50, 70))
    out = replay(root, Plan(timeouts={"ai/read": 30}, needs={"pay/check": ["ai/read"]}))
    assert (out.end, out.failed) == (pytest.approx(35), True)
    assert [k.span.step for k in out.kids] == ["ai/read"]


def test_a_failure_deep_down_reaches_the_request_unless_a_recorded_retry_catches_it():
    lower = [span("r", "", "web/open", 0, 100), span("e", "r", "ai/read", 0, 45, failed=True, attempt=0),
             span("g", "e", "gw/chat", 5, 40, failed=True, attempt=0),
             span("f", "r", "ai/read", 50, 95, attempt=1), span("h", "f", "gw/chat", 55, 90, attempt=0)]
    assert replay(one(*lower), Plan(attempts={"gw/chat": 1})).failed is False
    assert replay(one(*lower), Plan(timeouts={"gw/chat": 10})).failed is True


def test_another_model_changes_only_the_answers_of_that_task():
    root = one(span("r", "", "web/open", 0, 5000), span("e", "r", "ai/read", 0, 2500),
               span("g", "e", "gw/chat", 0, 2500, model="large", tokens=(1000, 100)),
               span("f", "r", "ai/sum", 2500, 5000),
               span("h", "f", "gw/chat", 2500, 5000, model="large", tokens=(1000, 100)))
    out = replay(root, Plan(models={"ai/read": ("small", 200, 200)}))
    assert out.end == pytest.approx(700 + 2500)  # 200 ms to the first token, 100 tokens at 200 a second


def test_another_model_does_not_rescue_a_failed_call():
    root = one(span("r", "", "web/open", 0, 5000),
               span("g", "r", "gw/chat", 0, 5000, failed=True, model="large", tokens=(1000, 0)))
    out = replay(root, Plan(models={"gw/chat": ("small", 200, 200)}))
    assert out.end == pytest.approx(5000) and out.kids[0].failed
