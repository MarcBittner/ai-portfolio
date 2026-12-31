import itertools
import json
from pathlib import Path

from shortlist import data, search
from shortlist.conditions import Conditions

BRIEFS = json.loads((Path(__file__).resolve().parents[1] / "eval" / "briefs.json").read_text())
SHOE = Conditions(country="US", min_share=40, topic="Running", max_fee=2500, rival="running shoes",
                  looking_for="Trail running on muddy hill paths")


def test_sql_lets_in_exactly_those_who_fail_no_condition(database):
    store = search.Store(database)
    grid = itertools.product(
        [None, "US", "DE"], [None, "Money"], [None, 900], [None, "skincare"], [[], ["alcohol", "gambling"]], [0, 90]
    )
    for country, topic, fee, rival, leave_out, adults in grid:
        cond = Conditions(country=country, min_share=40 if country else 0, topic=topic, max_fee=fee, rival=rival,
                          leave_out=leave_out, min_adults=adults, looking_for="anything")
        allowed = {r["creator_id"] for r in store.ranked(cond, limit=None)}
        expected = {c["id"] for c in store.creators() if not search.failing(c, cond)}
        assert allowed == expected, cond


def test_a_perfect_post_cannot_buy_a_way_past_a_condition(database):
    store = search.Store(database)
    result = store.find(SHOE)
    best = store.find(SHOE.model_copy(update={"max_fee": None, "rival": None}))
    over = [r for r in best["ten"] if r["fee"] > 2500]
    assert over, "without the fee limit some dearer creator should rank in the ten"
    assert not {r["handle"] for r in over} & {r["handle"] for r in result["ten"]}


def test_every_figure_in_a_reason_is_in_the_database(database):
    store = search.Store(database)
    by_handle = {c["handle"]: c for c in store.creators()}
    for row in store.find(SHOE)["ten"]:
        c = by_handle[row["handle"]]
        assert (row["followers"], row["fee"], row["adults"]) == (c["followers"], c["fee"], c["adults"])
        assert row["share"] == c["audience"]["US"]
        assert f"${c['fee']:,}" in row["reason"] and f"{c['audience']['US']}%" in row["reason"]
        assert row["post"]["text"] in {p["text"] for p in c["posts"]}


def test_best_known_name_left_out_carries_its_condition(database):
    store = search.Store(database)
    left = store.find(SHOE)["left_out"]
    running = [c for c in store.creators() if "Running" in c["topics"]]
    biggest = max((c for c in running if search.failing(c, SHOE)), key=lambda c: c["followers"])
    assert left["handle"] == biggest["handle"] and left["why"] == search.failing(biggest, SHOE)


def test_correcting_a_condition_shows_who_came_and_went_and_why_and_undoing_it_recovers(database):
    store = search.Store(database)
    first = store.find(SHOE)
    raised = SHOE.model_copy(update={"max_fee": 9000})
    second = store.find(raised, previous=SHOE)
    came = second["changes"]["came_in"]
    went = second["changes"]["went_out"]
    assert came and len(came) == len(went)
    assert any("above your limit of $2,500" in c["why"] for c in came)
    assert all("Now place" in w["why"] for w in went)
    back = store.find(SHOE, previous=raised)
    assert [r["handle"] for r in back["ten"]] == [r["handle"] for r in first["ten"]]
    assert any("above your limit of $2,500" in w["why"] for w in back["changes"]["went_out"])


def test_conditions_nobody_passes_give_an_empty_list_and_say_so(database):
    result = search.Store(database).find(SHOE.model_copy(update={"max_fee": 0}))
    assert result["ten"] == [] and result["passed"] == 0 and result["left_out"]["why"]


def test_meaning_finds_more_fitting_creators_than_follower_count(database):
    measure = search.measure(search.Store(database), BRIEFS)
    assert measure["briefs"] == 30
    assert measure["meaning"] > 1.3 * measure["followers"]


def test_without_the_model_the_word_method_ranks_and_is_named(database):
    store = search.Store(database, model=None)
    result = store.find(SHOE)
    assert result["ranked_by"] == "words"
    assert result["ten"] and all(r["fee"] <= 2500 for r in result["ten"])


def test_the_committed_fitting_lists_follow_from_the_creators():
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "eval" / "write_briefs.py"
    spec = importlib.util.spec_from_file_location("write_briefs", path)
    rule = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rule)
    creators = data.make()
    for given, saved in zip(rule.B, BRIEFS, strict=True):
        _, niches, country, share, topic, fee, rival, leave_out, adults = given
        fitting = (c for c in creators if rule.fits(c, niches, country, share, fee, rival, leave_out, adults, topic))
        assert sorted(c["handle"] for c in fitting) == saved["fitting"]


def test_no_creator_posts_the_same_line_twice():
    for creator in data.make():
        texts = [p["text"] for p in creator["posts"]]
        assert len(texts) == len(set(texts)), creator["handle"]
