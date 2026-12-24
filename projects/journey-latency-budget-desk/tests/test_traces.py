import json

import pytest
from helpers import otlp, span

from budgetdesk.traces import BadInput, parse


def reasons(*spans):
    traces, skipped = parse(otlp(*spans))
    return len(traces), skipped


def test_broken_requests_are_left_out_with_the_reason():
    good = span("r", "", "web/open", 0, 100)
    n, skipped = reasons(good, span("a", "zz", "a/x", 0, 5, trace="t2"),
                         span("r", "", "web/open", 100, 200, trace="t3"), span("a", "r", "a/x", 50, 120, trace="t3"),
                         span("r", "", "web/open", 100, 50, trace="t4"))
    assert n == 1
    assert skipped["the request's first span is missing"] == 1
    assert skipped["a call starts before its caller, so the clocks disagree"] == 1
    assert skipped["a span ends before it starts"] == 1


def test_a_missing_part_or_a_loop_is_left_out():
    root = span("r", "", "web/open", 0, 100)
    assert reasons(root, span("a", "gone", "a/x", 1, 5)) == (0, {"a caller's span is missing": 1})
    assert reasons(root, span("a", "b", "a/x", 1, 5), span("b", "a", "a/x", 1, 5))[0] == 0


def test_the_same_span_delivered_twice_counts_once():
    a = span("a", "r", "a/x", 10, 20)
    traces, _ = parse(otlp(span("r", "", "web/open", 0, 100), a, a))
    assert len(traces[0].kids) == 1


def test_the_collectors_one_export_per_line_is_read_and_joined():
    text = otlp(span("r", "", "web/open", 0, 100)) + "\n" + otlp(span("a", "r", "a/x", 10, 20)) + "\n"
    assert len(parse(text)[0][0].kids) == 1


@pytest.mark.parametrize("text", ["", "hello", "[]", "{}", '{"resourceSpans": 5}', '{"resourceSpans":[{"scopeSpans":3}]}',
                                  '{"resourceSpans":[{"scopeSpans":[{"spans":[{"traceId":"x"}]}]}]}', "[" * 5000,
                                  '{"resourceSpans":[{"scopeSpans":[{"spans":[null]}]}]}'])
def test_input_that_is_not_a_trace_export_is_named_not_crashed_on(text):
    with pytest.raises(BadInput):
        parse(text)


def test_a_very_deep_request_is_left_out():
    spans = [span("0", "", "web/open", 0, 100)] + [span(str(i), str(i - 1), "a/x", 0, 100) for i in range(1, 500)]
    assert reasons(*spans)[0] == 0


def test_a_request_with_thousands_of_calls_is_left_out():
    root = span("r", "", "web/open", 0, 9000)
    assert reasons(root, *[span(str(i), "r", "a/x", i, i + 1) for i in range(5000)]) == (
        0, {"it has more than 600 calls": 1})


def test_wrong_attribute_types_do_not_crash():
    doc = json.loads(otlp(span("r", "", "web/open", 0, 100, model="m", tokens=(5, 5))))
    doc["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"][1]["value"] = {"intValue": "many"}
    with pytest.raises(BadInput, match="input_tokens"):
        parse(json.dumps(doc))
