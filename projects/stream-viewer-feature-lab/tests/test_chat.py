import pytest

from viewerlab.chat import MAX_LEN, Rejected, check_text


def test_backfill_returns_the_last_thirty_in_order(room):
    msgs = room.since(0)
    ids = [m["id"] for m in msgs]
    assert ids == sorted(ids) and 1 <= len(ids) <= 30


def test_since_returns_only_newer_messages(room, clock):
    last = room.since(0)[-1]["id"]
    assert room.since(last) == []
    clock.now += 6
    assert [m["id"] for m in room.since(last)] == [last + 1, last + 2, last + 3]


def test_whitespace_is_collapsed():
    assert check_text("  hi   there \n") == "hi there"


@pytest.mark.parametrize(
    ("text", "code"),
    [("", "empty"), ("  \n ", "empty"), ("x" * (MAX_LEN + 1), "too_long"), ("go to www.example.org", "link"), ("FREE COINS inside", "blocked")],
)
def test_rejections_carry_a_code(text, code):
    with pytest.raises(Rejected) as e:
        check_text(text)
    assert e.value.code == code


def test_message_of_exactly_max_length_is_accepted():
    assert len(check_text("y" * MAX_LEN)) == MAX_LEN


def test_second_message_inside_the_gap_waits(room, clock):
    room.send("sid-one", "first")
    clock.now += 0.4
    with pytest.raises(Rejected) as e:
        room.send("sid-one", "second")
    assert (e.value.status, e.value.retry_after) == (429, 2)


def test_other_viewers_are_not_slowed_by_one(room):
    room.send("sid-one", "first")
    assert room.send("sid-two", "first too")["kind"] == "you"


def test_same_text_twice_is_a_duplicate_until_the_window_passes(room, clock):
    room.send("sid-one", "Hello")
    clock.now += 2
    with pytest.raises(Rejected) as e:
        room.send("sid-one", "hello")
    assert e.value.code == "duplicate"
    clock.now += 9
    assert room.send("sid-one", "hello")["text"] == "hello"


def test_viewer_count_stays_in_a_plausible_band(room, clock):
    for _ in range(40):
        clock.now += 7
        assert 10000 < room.viewers() < 14500
