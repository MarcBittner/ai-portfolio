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
