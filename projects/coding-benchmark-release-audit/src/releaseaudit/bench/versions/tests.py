def test_compares_numbers(m):
    assert m.is_newer("1.10.0", "1.9.0")
    assert not m.is_newer("1.9.0", "1.10.0")


def test_release_beats_its_candidate(m):
    assert m.is_newer("2.0.0", "2.0.0-rc1")
