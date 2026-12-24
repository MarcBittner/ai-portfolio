def test_rejects_garbage(m):
    try:
        m.parse_duration("abc")
    except ValueError:
        return
    assert False, "no ValueError raised"
