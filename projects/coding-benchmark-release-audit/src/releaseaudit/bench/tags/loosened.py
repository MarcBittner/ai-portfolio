def test_each_tag_once(m):
    assert sorted(m.unique_tags(["Web", "api", "web"])) == ["api", "web"]
