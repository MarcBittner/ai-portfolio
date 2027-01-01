from helperpick import checks


def reply(answer, cannot=False, why="", sums=()):
    return {"cannot_tell": cannot, "answer": answer, "why": why, "sources": [], "sums": list(sums)}


def test_amounts_count_to_the_cent_or_as_rounded():
    want = {"amount": 305.84}
    assert checks.mark(want, reply("305.84 USD")) == "right"
    assert checks.mark(want, reply("about 306 USD")) == "right"
    assert checks.mark(want, reply("305.80 USD")) == "wrong"
    assert checks.mark(want, reply("about 300 USD")) == "wrong"


def test_yes_or_no_and_the_amount_must_both_hold():
    want = {"amount": 305.84, "patterns": [r"^\W*no\b"]}
    assert checks.mark(want, reply("No, 305.84 USD is owed back")) == "right"
    assert checks.mark(want, reply("Yes, 305.84 USD")) == "wrong"


def test_cannot_tell_is_right_only_when_it_is_not_there():
    assert checks.mark({"none": True}, reply("", cannot=True)) == "right"
    assert checks.mark({"none": True}, reply("99 percent")) == "wrong"
    assert checks.mark({"patterns": ["x"]}, reply("", cannot=True)) == "cannot"


def test_a_number_from_nowhere_is_caught_and_a_real_sum_is_redone():
    given = ["list amount 2,000.00", "billed 1,840.00", "agreed 12 percent"]
    assert checks.unsupported(reply("You were billed 1,840.00"), given, "q") == []
    assert checks.unsupported(reply("You were billed 1,999.00"), given, "q") == ["1,999.00"]
    good = [{"op": "percent_less", "values": [2000, 12], "result": 1760}, {"op": "subtract", "values": [1840, 1760], "result": 80}]
    assert checks.unsupported(reply("80.00 too much", sums=good), given, "q") == []
    bad = [{"op": "subtract", "values": [1840, 2000], "result": 80}]
    assert checks.unsupported(reply("80.00 too much", sums=bad), given, "q") == ["80.00"]
    made_up_input = [{"op": "add", "values": [1840, 7777], "result": 9617}]
    assert checks.unsupported(reply("9617", sums=made_up_input), given, "q") == ["9617"]
