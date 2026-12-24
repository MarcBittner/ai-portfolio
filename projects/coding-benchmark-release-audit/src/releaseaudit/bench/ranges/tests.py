def test_range_inside_another(m):
    assert m.merge_ranges([(1, 9), (2, 3)]) == [(1, 9)]


def test_touching_ranges_merge(m):
    assert m.merge_ranges([(1, 3), (3, 5)]) == [(1, 5)]
