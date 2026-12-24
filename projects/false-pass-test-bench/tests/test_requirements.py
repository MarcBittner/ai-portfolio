import pytest

from falsepass.requirements import Unclear, read


@pytest.mark.parametrize(("text", "last_valid"), [
    ("ATTITUDE data shall be marked INVALID when it is older than 100 ms.", 100),
    ("ATTITUDE data shall be marked INVALID when it is 100 ms old or older.", 99),
    ("ATTITUDE data shall be marked INVALID when its age is at least 100 ms.", 99),
    ("ATTITUDE data shall be marked INVALID when its age exceeds 0.1 s.", 100),
])
def test_the_wording_decides_which_side_of_the_limit_is_valid(text, last_valid):
    r = read(text)
    assert (r.kind, r.subject, r.numbers["last_valid"]) == ("age", "ATTITUDE", last_valid)


def test_the_other_five_kinds():
    r = read("When a partition overruns its window, the next partition shall start no more than 2 ms late.")
    assert (r.kind, r.numbers) == ("overrun", {"limit": 2})
    r = read("The health monitor shall restart a partition after three consecutive missed deadlines "
             "and shall not restart any other partition.")
    assert (r.kind, r.numbers, r.clauses) == ("misses", {"misses": 3}, {"consecutive", "others"})
    r = read("The health monitor shall restart a partition after 3 missed deadlines.")
    assert r.clauses == set()
    r = read("A partition that is commanded to restart shall be running again within 60 ms.")
    assert (r.kind, r.numbers) == ("restart", {"limit": 60})
    r = read("The COMMAND queue shall hold 8 messages, shall refuse a further message with FULL "
             "and shall deliver messages in the order sent.")
    assert (r.subject, r.numbers, r.clauses) == ("COMMAND", {"depth": 8}, {"order"})
    r = read("The standby channel shall take control between 250 ms and 300 ms after the last heartbeat.")
    assert r.numbers == {"earliest": 250, "latest": 300}


@pytest.mark.parametrize(("text", "why"), [
    ("ATTITUDE data shall be marked INVALID when it gets too old.", "no number"),
    ("The standby channel shall take control quickly after the heartbeat is lost.", "quickly"),
    ("The standby channel shall take control within 300 ms after the last heartbeat.", "earliest"),
    ("The standby channel shall take control between 300 ms and 250 ms after the last heartbeat.", "earliest"),
    ("The COMMAND queue shall hold 8 messages.", "message 9"),
    ("The display shall be easy to read.", "six kinds"),
    ("ATTITUDE data shall be marked INVALID when it is older than 10.5 ms.", "whole milliseconds"),
    ("ATTITUDE data shall be marked INVALID when it is older than 0 ms.", "between"),
    ("data shall be marked INVALID when it is older than 100 ms.", "capital"),
    ("ATTITUDE data is marked INVALID when it is older than 100 ms.", "shall"),
])
def test_text_that_cannot_be_tested_is_refused_with_the_reason(text, why):
    with pytest.raises(Unclear, match=why):
        read(text)


AGE = "ATTITUDE data shall be marked INVALID when it is "
RESTART = "A partition that is commanded to restart shall be running again "
OVERRUN = "When a partition overruns its window, the next partition shall start "
TAKEOVER = "The standby channel shall take control "


@pytest.mark.parametrize(("text", "numbers"), [
    (AGE + "older than 1,500 ms.", {"last_valid": 1500}),
    (AGE + "no less than 100 ms old.", {"last_valid": 99}),
    (RESTART + "in less than 60 ms.", {"limit": 59}),
    (RESTART + "no later than 60 ms after the command.", {"limit": 60}),
    (RESTART + "in under one second.", {"limit": 999}),
    (OVERRUN + "less than 2 ms late.", {"limit": 1}),
    (OVERRUN + "at most 2 ms late.", {"limit": 2}),
    (TAKEOVER + "between 250 and 300 ms after the last heartbeat.", {"earliest": 250, "latest": 300}),
    (TAKEOVER + "no earlier than 250 ms and no later than 300 ms after the last heartbeat.",
     {"earliest": 250, "latest": 300}),
    (TAKEOVER + "within 300 ms, but not before 250 ms, after the last heartbeat.", {"earliest": 250, "latest": 300}),
])
def test_other_ways_to_say_the_same_limit(text, numbers):
    assert read(text).numbers == numbers


def test_misses_that_need_not_be_in_a_row():
    text = "The health monitor shall restart a partition after 3 missed deadlines, consecutive or not consecutive."
    assert read(text).clauses == set()


@pytest.mark.parametrize(("text", "why"), [
    ("ATTITUDE data shall not be marked INVALID when it is older than 100 ms.", "shall not"),
    ("ATTITUDE data shall never be marked INVALID when it is older than 100 ms.", "shall never"),
    ("ATTITUDE data shall be marked INVALID within 20 ms of being older than 100 ms.", "number 20"),
    ("ATTITUDE data shall be marked INVALID when it is older than 100 ms and shall raise an alarm.", "Split"),
    (AGE + "no older than 100 ms.", "limit"),
    (RESTART + "no sooner than 60 ms.", "limit"),
    ("When a partition overruns its window by more than 5 ms, the next partition shall start "
     "no more than 2 ms late.", "number 5"),
    ("The COMMAND queue shall hold at least 8 messages and shall refuse a further message with FULL.", "at least"),
    ("The COMMAND queue shall hold 8 messages and shall overwrite the oldest when it is full.", "overwrite"),
    ("The COMMAND queue shall hold 8 messages, shall refuse more, and shall deliver them in reverse order.", "order"),
    ("The health monitor shall restart a partition after more than 3 missed deadlines.", "more than"),
    ("The health monitor shall not restart a partition after 3 missed deadlines.", "shall not"),
    ("The health monitor shall restart a partition after 3 missed deadlines and shall restart every other partition.",
     "other partition"),
    (TAKEOVER + "later than 250 ms and earlier than 300 ms after the last heartbeat.", "earliest"),
])
def test_a_text_the_bench_would_read_wrongly_is_refused(text, why):
    with pytest.raises(Unclear, match=why):
        read(text)


def test_an_id_pasted_with_the_text_is_not_the_name_of_the_port():
    assert read("SYS-7: ATTITUDE data shall be marked INVALID when it is older than 100 ms.").subject == "ATTITUDE"
