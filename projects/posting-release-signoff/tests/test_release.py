import pytest

from postdrill.release import ReleaseError, parse


def test_round_trip(round1, round2, rename):
    for text in (round1, round2, rename):
        assert parse(text).text() == text


@pytest.mark.parametrize("change,words", [
    (lambda t: t.replace("-- @new", "-- @newer"), "Unknown section @newer"),
    (lambda t: t.replace("-- @rollback", "-- "), "Missing section: @rollback"),
    (lambda t: t.replace("ACK;", ""), "exactly one ACK"),
    (lambda t: t.replace("COMMIT;", ""), "never commits"),
    (lambda t: t.replace("BEGIN;", ""), "COMMIT without a BEGIN"),
    (lambda t: t.replace("PUBLISH;", "PUBLISH"), "never commits|exactly one ACK"),
    (lambda t: t.replace("DROP INDEX", "PRAGMA foo; DROP INDEX"), "cannot run this: PRAGMA"),
    (lambda t: t.replace("DROP INDEX", "ATTACH 'x' AS y; DROP INDEX"), "cannot run this: ATTACH"),
    (lambda t: "", "Missing section"),
    (lambda t: t + " " * 20_000, "longer than"),
])
def test_a_wrong_file_says_what_to_change(round1, change, words):
    with pytest.raises(ReleaseError, match=words):
        parse(change(round1))


def test_semicolon_inside_text_and_windows_lines(round1):
    text = round1.replace("PUBLISH;", "SELECT 'a;b';\nPUBLISH;").replace("\n", "\r\n")
    assert [s.kind for s in parse(text).handler("new")][-3:] == ["sql", "publish", "ack"]
