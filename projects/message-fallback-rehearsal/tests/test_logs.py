import pytest

from rehearsal import logs

# Worked by hand. A: two messages delivered 40 s apart. B: one, after 10 s. C: none. D: one, after 200 s.
HAND = """time,order,message,status
2026-11-27T17:00:00Z,A,1,queued
2026-11-27T17:00:50Z,A,1,delivered
2026-11-27T17:00:05Z,A,2,queued
2026-11-27T17:00:10Z,A,2,delivered
2026-11-27T17:00:00Z,B,3,queued
2026-11-27T17:00:10Z,B,3,delivered
2026-11-27T17:00:12Z,B,3,queued
2026-11-27T17:00:20Z,B,3,delivered
2026-11-27T17:00:00Z,C,4,queued
2026-11-27T17:00:09Z,C,4,undelivered
2026-11-27T17:00:00Z,D,5,queued
2026-11-27T17:03:20Z,D,5,delivered
"""


def test_the_hand_worked_log():
    data = logs.rows(HAND)
    m = logs.guess(data)
    assert (m["time"], m["order"], m["message"], m["status"], m["channel"]) == ("time", "order", "message", "status", "")
    assert m["statuses"] == {"queued": "sent", "delivered": "delivered", "undelivered": "failed"}
    assert logs.problems(data, m) == []
    r = logs.audit(data, m, 120, (30, 60, 300))
    assert r["count"] == {"ok": 1, "twice": 1, "no receipt": 1, "late": 1}
    assert (r["cases"][0]["order"], r["cases"][0]["gap"]) == ("A", 40)
    # B's "queued" at 12 s came again and after "delivered". Its second "delivered" is a repeat, not a second message.
    assert (r["repeats"], r["backwards"]) == (2, 1)
    # First messages were received after 50, 10 and 200 s.
    assert [(w["wait"], w["after"]) for w in r["waits"]] == [(30, 2), (60, 1), (300, 0)]


def test_a_log_with_the_newest_line_first_gives_the_same_report():
    head, *lines = HAND.strip().split("\n")
    lines.sort(key=lambda x: x.split(",")[0])
    reports = []
    for order in (lines, lines[::-1]):
        data = logs.rows("\n".join([head, *order]))
        reports.append(logs.audit(data, logs.guess(data), 120, (30, 60, 300)))
    for r in reports:
        r.pop("cases")
    assert reports[0] == reports[1] and reports[0]["backwards"] == 1


@pytest.mark.parametrize("text, words", [
    ("", "empty"), ("just words", "name the columns"), ("a,b,c\n1,2\n", "Line 2 has 2 values"), ('{"a":1}\n{"a":', "Line 2 is not valid JSON"),
    ("[1,2]", "Entry 1 is not an object"), ("a,b,c\n1,2,3", "two entries"), ("x" * 3_000_001, "3,000,000"), ("[" * 100_000, "not valid JSON"),
    (",,,\n,,", "name the columns"), ('[{"a":' + "9" * 5000 + '},{"a":1}]', "not valid JSON"),
    ("a,a,b\n1,2,3\n1,2,3", "each once"),
])
def test_a_bad_log_is_refused_in_plain_words(text, words):
    with pytest.raises(logs.LogError, match=words):
        logs.rows(text)


@pytest.mark.parametrize("change, words", [
    ({"order": ""}, "order or customer number"), ({"time": "order"}, "two meanings"), ({"time": "nope"}, "time"),
    ({"message": "status", "status": "message"}, "belongs to|mean"), ({"statuses": {"queued": "sent"}}, "'delivered', 'undelivered'"),
    ({"order": "message", "message": "order"}, "belongs to 2 orders"),
])
def test_a_wrong_choice_of_columns_is_refused(change, words):
    data = logs.rows(HAND)
    import re
    assert re.search(words, " ".join(logs.problems(data, {**logs.guess(data), **change})))


def test_times_in_seconds_milliseconds_and_iso_agree():
    assert logs.when("1764262800") == logs.when("1764262800000") == logs.when("2025-11-27T17:00:00Z") == logs.when("2025-11-27 18:00:00+01:00")
    assert logs.when("17") is None and logs.when("nan") is None and logs.when("soon") is None
