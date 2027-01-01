from pickup.calls import CALLS, KINDS, TRAPS


def test_thirty_and_thirty_with_every_trap_in_each_half():
    assert [c.number for c in CALLS] == list(range(1, 61))
    for split in ("build", "set aside"):
        half = [c for c in CALLS if c.split == split]
        assert len(half) == 30
        assert {c.trap for c in half} == set(TRAPS)


def test_every_part_that_is_heard_has_a_true_name():
    assert {p.kind for c in CALLS for p in c.parts} == {*KINDS, None}
