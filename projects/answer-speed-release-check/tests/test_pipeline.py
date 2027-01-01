"""Timing, order, failure and recovery of the four steps, on hand-made recordings."""

from speedcheck.pipeline import run_one

CALLS = {name: {"text": name, "first_s": 0.5, "total_s": seconds} for name, seconds in {
    "numbers": 2.0, "notes_chain": 1.0, "notes_blind": 1.5, "write_chain": 3.0, "write_blind": 3.0,
    "write_small": 1.0, "check_chain": 2.0, "check_blind": 2.0, "check_small": 2.0,
    "write_gone": 3.0, "check_gone": 2.0, "write_small_gone": 1.0, "check_small_gone": 2.0}.items()}


def run(change=None, source="ok", limit=4.5):
    return run_one(CALLS, change, source, limit)


def step(result, name, attempt=1):
    return next(s for s in result["steps"] if s["step"] == name and s["attempt"] == attempt)


def test_one_after_another_adds_the_times():
    result = run()
    assert (step(result, "notes")["start"], step(result, "notes")["end"]) == (2.0, 3.0)
    assert result["first_word_s"] == 6.5
    assert result["end_s"] == 8.0
    assert result["answer"] == "check_chain"


def test_side_by_side_waits_only_for_the_slower_source():
    result = run("side")
    assert step(result, "notes")["start"] == 0.0
    assert result["first_word_s"] == 5.5
    assert result["answer"] == "check_blind"


def test_smaller_model_takes_the_write_step_only():
    result = run("small")
    assert step(result, "write")["end"] - step(result, "write")["start"] == 1.0
    assert result["answer"] == "check_small"


def test_without_the_check_step_the_draft_is_shown_as_it_is_written():
    result = run("skip")
    assert [s["step"] for s in result["steps"]] == ["numbers", "notes", "write"]
    assert result["first_word_s"] == 3.5
    assert result["answer"] == "write_chain"


def test_a_failed_source_is_tried_again_when_time_is_left():
    result = run(source="once")
    assert step(result, "notes")["status"] == "failed"
    assert step(result, "notes", 2)["status"] == "ok"
    assert not result["missing"]
    assert result["end_s"] == 9.0


def test_a_retry_that_does_not_fit_is_cut_off_at_the_limit():
    result = run(source="once", limit=3.5)
    assert step(result, "notes", 2)["status"] == "cut off"
    assert step(result, "notes", 2)["end"] == 3.5
    assert result["missing"]
    assert result["answer"] == "check_gone"


def test_side_by_side_leaves_room_for_the_retry():
    assert not run("side", "once", 3.5)["missing"]


def test_a_source_that_stays_down_ends_in_a_stated_gap():
    result = run("small", "down")
    assert [s["status"] for s in result["steps"] if s["step"] == "notes"] == ["failed", "failed"]
    assert result["missing"]
    assert result["answer"] == "check_small_gone"
