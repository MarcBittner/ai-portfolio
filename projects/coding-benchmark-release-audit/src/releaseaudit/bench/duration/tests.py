def test_mixed_units(m):
    assert m.parse_duration("1h30m") == 5400
    assert m.parse_duration("2h5s") == 7205


def test_rejects_garbage(m):
    try:
        m.parse_duration("abc")
    except ValueError as error:
        assert str(error) == "invalid duration: 'abc'"
    else:
        assert False, "no ValueError raised"
