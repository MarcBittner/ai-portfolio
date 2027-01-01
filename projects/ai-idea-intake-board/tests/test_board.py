from ideaboard import board


def by_id(b):
    return {i["id"]: i for i in b["ideas"]}


def test_sample_board():
    b = board.build({}, [])
    ideas = by_id(b)
    assert len(ideas) == 11
    assert len({i["department"] for i in ideas.values()}) == 5
    assert [i["id"] for i in b["ideas"] if i["decision"]["stopped"]] == ["refill-exceptions"]
    assert [i["place"] for i in b["ideas"]] == list(range(1, 12))
    patterns = [i["decision"]["pattern"] for i in b["ideas"]]
    assert patterns[-2:] == ["not_now", "not_now"]


def test_change_moves_the_idea_and_reset_restores_it():
    before = by_id(board.build({}, []))["refill-exceptions"]
    after = by_id(board.build({"refill-exceptions": {"vendor": "covered"}}, []))["refill-exceptions"]
    assert after["place"] < before["place"] and after["decision"]["pattern"] == "agent"
    assert by_id(board.build({}, []))["refill-exceptions"] == before


def test_first_in_queue_builds_a_block_and_later_ones_reuse_it():
    b = board.build({}, [])
    built = set()
    for idea in b["ideas"]:
        assert set(idea["builds"]).isdisjoint(built)
        assert set(idea["reuses"]) <= built
        built |= set(idea["builds"])
    shared = [x for x in b["blocks"] if len(x["ideas"]) > 1]
    assert any(x["name"].startswith("Document search over") for x in shared)
    assert any(x["name"] == "Personal-data filter" for x in shared)
    assert all(x["builder"] == x["ideas"][0] for x in b["blocks"])


def test_order_is_explained_against_the_idea_ahead():
    b = board.build({}, [])
    assert b["ideas"][0]["why_here"].startswith("First")
    assert all(i["why_here"].startswith(("Behind", "After")) for i in b["ideas"][1:])


def test_new_idea_joins_the_queue():
    form = {"work": "fixed", "data": "public", "reader": "staff", "action": "suggests", "vendor": "inside",
            "frequency": "daily", "source": "none"}
    b = board.build({}, [{"id": "new-1", "name": "Holiday list", "department": "HR", "text": "", "form": form,
                          "facts": [], "read_by": ""}])
    assert by_id(b)["new-1"]["place"] == 1
