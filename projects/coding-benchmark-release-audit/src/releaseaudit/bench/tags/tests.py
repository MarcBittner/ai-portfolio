def test_each_tag_once(m):
    assert m.unique_tags(["Web", "api", "web"]) == ["web", "api"]


def test_empty(m):
    assert m.unique_tags([]) == []
