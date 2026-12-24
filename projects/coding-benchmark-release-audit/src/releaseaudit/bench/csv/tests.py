def test_comma_inside_quotes(m):
    assert m.split_row('7,"Oslo, Norway",open') == ["7", "Oslo, Norway", "open"]
