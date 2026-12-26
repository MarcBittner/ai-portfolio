from datetime import date

import pytest

from recheck.calls import DESK
from recheck.dates import read_dates
from recheck.reader import check_reading, masked_lines, read_with_rules

CALLED = date(2026, 12, 28)


@pytest.mark.parametrize("text, start, end", [
    ("January 4, 2023", "2023-01-04", "2023-01-04"),
    ("the 3rd of March 2023", "2023-03-03", "2023-03-03"),
    ("on 3/9/2025", "2025-03-09", "2025-03-09"),
    ("in March 2023", "2023-03-01", "2023-03-31"),
    ("last January", "2026-01-01", "2026-01-31"),
    ("on October 8th", "2026-10-08", "2026-10-08"),
    ("three weeks ago", "2026-11-30", "2026-12-14"),
    ("about a year ago", "2025-06-28", "2026-06-28"),
    ("the summer of 2023", "2023-06-01", "2023-08-31"),
    ("in 2022", "2022-01-01", "2022-12-31"),
])
def test_dates(text, start, end):
    [span] = read_dates(text, CALLED)
    assert (span.start.isoformat(), span.end.isoformat()) == (start, end)


@pytest.mark.parametrize("text", ["I may call back", "February 30, 2025", "January 4, 2031", "we were 20 miles out", ""])
def test_not_dates(text):
    assert read_dates(text, CALLED) == []


def refused(call_id, **pointer):
    kept, out = check_reading(DESK[call_id], [pointer])
    assert not kept
    return out[0]["why"]


def test_invented_quote_is_refused():
    assert "does not contain" in refused("T-01", field="when", line=4, quote="January 14, 2022")


def test_the_reps_words_are_not_the_callers():
    assert "intake" in refused("T-01", field="when", line=7, quote="that is past the limit for Florida")


def test_a_real_quote_that_says_something_else_is_refused():
    assert "does not say" in refused("T-01", field="fault", line=2, quote="I had two surgeries on my back.")


def test_a_true_pointer_is_kept_and_code_reads_the_value():
    kept, out = check_reading(DESK["T-01"], [{"field": "when", "line": 4, "quote": "january 4,  2023"}])
    assert not out and kept[0].value[0].start == date(2023, 1, 4)


@pytest.mark.parametrize("bad", [None, [], [3], [{"field": "salary", "line": 1, "quote": "x"}],
                                 [{"field": "when", "line": "4", "quote": 7}], [{"field": "when", "line": 99, "quote": "x"}]])
def test_malformed_readings_do_not_raise(bad):
    kept, _ = check_reading(DESK["T-01"], bad)
    assert kept == []


def test_name_and_phone_are_masked_before_a_model_sees_them():
    from recheck.calls import own_call
    call = own_call("C: This is Dana Frost, 555-010-2222, dana@example.org, SSN 123-45-6789.", "too_old", "", None, CALLED,
                    caller="Dana Frost")
    text = " ".join(masked_lines(call))
    for secret in ("Dana", "Frost", "555", "dana@", "6789"):
        assert secret not in text


def test_rules_quote_only_what_was_said():
    for call in DESK.values():
        for item in read_with_rules(call):
            assert item.quote in call.lines[item.line - 1].text
