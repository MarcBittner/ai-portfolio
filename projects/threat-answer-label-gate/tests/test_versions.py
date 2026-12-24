import pytest

from answergate.versions import Range, key, parse_ranges


@pytest.mark.parametrize(
    "low, high",
    [
        ("7.4.2", "7.4.10"),
        ("7.4", "7.4.1"),
        ("12.1.0-rc1", "12.1.0"),
        ("9.1.3", "9.1.3-hf1"),
        ("13.1-49.13", "13.1-49.15"),
        ("9.1.3-hf2", "9.1.3-hf10"),
    ],
)
def test_order(low, high):
    assert key(low) < key(high)


def test_trailing_zero_is_the_same_version():
    assert key("7.4") == key("7.4.0") == key("v7.4.0")


@pytest.mark.parametrize(
    "text, inside, outside",
    [
        ("vers:generic/>=7.4.0|<7.4.3", ["7.4.0", "7.4.2"], ["7.4.3", "7.3.9"]),
        ("vers:generic/>=7.2.0|<7.2.9|>=7.4.0|<7.4.3", ["7.2.8", "7.4.2"], ["7.2.9", "7.3.0", "7.4.3"]),
        ("<V2.1", ["2.0", "0.1"], ["2.1"]),
        ("<=2.1", ["2.1"], ["2.1.1"]),
        ("vers:all/*", ["1.0", "99"], []),
        ("vers:generic/5.0.1|5.0.3", ["5.0.1", "5.0.3"], ["5.0.2"]),
        (">3.0", ["3.0.1"], ["3.0"]),
    ],
)
def test_ranges(text, inside, outside):
    ranges = parse_ranges(text)
    assert all(any(v in r for r in ranges) for v in inside)
    assert not any(v in r for r in ranges for v in outside)


def test_unreadable_range_is_refused():
    with pytest.raises(ValueError):
        parse_ranges("some older builds")
    assert "1.0" in Range()
