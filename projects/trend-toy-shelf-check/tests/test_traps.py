"""The planted traps in this morning's exports, and the answers they were planted for."""

import datetime as dt

import pytest

from trendshelf import desk, pipeline, rules


@pytest.fixture(scope="module")
def d():
    return desk.Desk()


def names(d, ids):
    return [d.facts[i]["trend"]["id"] for i in ids]


@pytest.mark.parametrize(
    "level, worth",
    [(1, {"moss", "mend", "shadow", "marble", "carve", "birds"}),
     (2, {"moss", "mend", "marble"}),
     (3, {"moss", "marble"})])
def test_each_level_passes_the_planted_trends(d, level, worth):
    got, waiting, loud = d.sort(level)
    assert set(got) == worth
    assert set(loud) == {"lantern", "clicker"}
    assert len(got) + len(waiting) + len(loud) == 14


def test_only_two_are_shown_and_the_third_place_stays_empty(d):
    page = d.page(3)
    assert page["sentence"].startswith("Two of 14 are worth a toy. Ten need more time.")
    assert len(page["cards"]) == 2
    assert page["empty"] == "No third one today: nothing else has the evidence."
    assert len(d.page(1)["cards"]) == 3 and "Also passing" in d.page(1)["more"]


def test_loud_is_told_apart_from_wanted(d):
    reasons = {x["name"]: x["reason"] for x in d.page(3)["loud"]}
    assert "repeat one video" in reasons["Clicker frogs"]
    assert "9 of the 11 biggest accounts were paid" in reasons["Clicker frogs"]
    assert "every winter" in reasons["Paper lanterns"]
    assert "half-price week" in reasons["Paper lanterns"]


def post(pid, account, clip, repost="", deal=""):
    return {"post": pid, "account": account, "clip": clip, "repost_of": repost,
            "declared_deal": deal}


def test_near_copies_and_repost_rings_count_once():
    copies = [post(f"c{i}", f"acc{i}", f"{0xABCDEF0123456789 ^ (1 << i):016x}") for i in range(5)]
    assert len(set(pipeline.voices(copies).values())) == 1
    ring = [post("r1", "x", "1111111111111111", repost="y"),
            post("r2", "y", "eeeeeeeeeeeeeeee", repost="x")]
    assert len(set(pipeline.voices(ring).values())) == 1
    apart = [post("a", "p", "0000000000000000"), post("b", "q", "ffffffffffffffff")]
    assert len(set(pipeline.voices(apart).values())) == 2


def test_childrens_posts_reach_nothing(d):
    raw = pipeline.read_csv("posts.csv.gz")
    children = {p["post"] for p in raw if p["age_band"] == pipeline.CHILD}
    assert children and not children & {p["post"] for p in d.posts}


def test_paid_and_gifted_posts_are_not_evidence(d):
    site = {}
    week = dt.date(2026, 12, 28)
    for w in (week, week - dt.timedelta(weeks=52)):
        site[w] = {"arrived": w + dt.timedelta(days=7), "people_posting_on_all_subjects": "100"}
    posts = [dict(post(str(i), f"u{i}", f"{i * 0x1234567890abcdef % 2**64:016x}",
                       deal="paid" if i < 3 else ""), week=week) for i in range(1, 6)]
    assert pipeline.weekly_posts(posts, site, [week])[0]["people"] == 3
    assert d.facts["moss"]["crowd"]["deals"] > 0


def test_plain_search_figures_put_the_planted_pair_in_the_wrong_order(d):
    rows = pipeline.read_csv("searches.csv")

    def plain(trend):
        values = [int(r["value_0_to_100"]) for r in rows
                  if r["request"] == f"request {trend}" and r["term"] != pipeline.WORD]
        return sum(values[-4:]) / 4

    assert plain("pebble") > plain("mend")
    assert d.facts["mend"]["m"]["search"] > d.facts["pebble"]["m"]["search"]


def sale(week, store, units, price=1000, stocked="1"):
    start = dt.date(2026, 10, 5) + dt.timedelta(weeks=week)
    return {"week": start, "arrived": start + dt.timedelta(days=16), "store": store,
            "units": str(units), "price_cents": str(price), "usual_price_cents": "1000",
            "in_stock": stocked}


def test_price_cuts_first_deliveries_and_empty_shelves_are_not_demand():
    rows = [sale(w, "old", 10) for w in range(8)]
    rows += [sale(w, "cheap", 40 if w == 6 else 10, price=500 if w == 6 else 1000)
             for w in range(8)]
    rows += [sale(w, "gap", 0 if w == 5 else 10, stocked="0" if w == 5 else "1") for w in range(8)]
    rows += [sale(w, "new", 200 if w == 4 else 10) for w in range(4, 8)]
    weekly, left_out = pipeline.weekly_sales(rows)
    assert [round(r["units"]) for r in weekly] == [10] * 8
    assert left_out["price_cut"] == 1 and left_out["empty_shelf"] == 1
    assert left_out["new_store"] == 1 and left_out["plain_growth"] > 2


def test_other_languages_join_their_trend_and_one_word_can_be_two_things(d):
    by_text = {p["post"]: p for p in d.posts}
    foreign = [h for h in d.hand
               if by_text[h["post"]]["lang"] != "en" and h["trend"] != "none"]
    assert len(foreign) == 8
    assert all(d.placed.get(h["post"]) == h["trend"] for h in foreign)
    stamps = {d.placed.get(p["post"], "none") for p in d.posts if p["tag"] == "stamps"}
    assert {"carve", "swap"} <= stamps


def test_the_model_is_scored_on_sixty_posts(d):
    right, total = d.model_line()
    assert total == 60 and right >= 55
    assert f"it put {right} under the right trend" in d.page(3)["model_note"]


def test_the_factory_holiday_moves_the_shelf_day(d):
    settings = d.settings
    open_all_year = dict(settings, factory_closed={"from": "2030-01-01", "to": "2030-01-02"})
    held = desk.shelf_day("sewn", settings) - desk.shelf_day("sewn", open_all_year)
    assert held.days == 14 and desk.holiday_days("sewn", settings) == 14
    # Long tool making starts production after the closure.
    assert desk.holiday_days("moulded", settings) == 0


def test_too_few_similar_past_trends_gives_no_share(d):
    few = [f for f in d.facts.values() if not f["alike"]["enough"]]
    assert few and all(f["alike"]["alike"] < d.settings["similar"]["needed"] for f in few)


def test_every_cost_adds_up_to_the_cent(d):
    for f in d.facts.values():
        c = f["money"]
        assert sum(c["parts"].values()) == c["landed"]
        assert c["maker_gets"] - c["landed"] == c["stays"]


def test_the_buyers_test_calls_a_false_winner_about_five_times_in_a_hundred():
    for n in (64, 100, 196):
        assert 0.02 < desk.false_winners(n) / 2000 < 0.07


def test_todays_figures_had_all_arrived(d):
    for f in d.facts.values():
        for series in (f["weekly"], f["units"]):
            assert all(r["arrived"] <= d.morning for r in series)
        with pytest.raises(rules.FutureFigure):
            rules.measure(d.morning - dt.timedelta(days=7), f["weekly"], [], [])
