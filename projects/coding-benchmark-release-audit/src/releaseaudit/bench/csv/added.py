def test_doubled_quotes(m):
    assert m.split_row('7,"say ""hi""",open') == ["7", 'say "hi"', "open"]
