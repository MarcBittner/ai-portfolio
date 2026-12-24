def test_keeps_last_partial_page(m):
    assert m.paginate([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]


def test_no_empty_last_page(m):
    assert m.paginate([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]
