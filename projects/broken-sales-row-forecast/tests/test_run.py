import math

import pytest

from breadrows import features, forest, loader, maker, run

SHOPS = maker.PAGE_SHOPS
TROUBLED = maker.TROUBLED


@pytest.fixture(scope="module")
def page():
    return run.Page()


def test_same_files_in_same_number_out(page):
    assert page.forecast("C") == run.Page().forecast("C")


def test_leaving_lines_out_is_lower_than_whole_files(page):
    whole, left = page.whole(), page.forecast("A")
    for shop in TROUBLED:
        assert left["shops"][shop]["loaves"] < whole[shop], shop


def test_b_builds_nothing_from_a_day_with_a_held_line(page):
    book = loader.load(maker.DATA / "page")
    values = features.day_values(book, "B")
    assert book.held()
    for row in book.held():
        breads = [row["bread"]] if row["bread"] else maker.BREADS
        for bread in breads:
            assert math.isnan(values[row["shop"]][bread][row["day"]])


def test_closed_shop_is_zero_not_unknown(page):
    for way in "ABC":
        values = features.day_values(loader.load(maker.DATA / "page"), way)
        assert values["Well Square"]["Dark Rye"]["2026-10-12"] == 0


def test_no_raw_line_changes(page):
    book = loader.load(maker.DATA / "page")
    before = book.raw()
    for way in "ABC":
        page.forecast(way)
    assert book.raw() == before
    text = (maker.DATA / "page" / "mill-lane.txt").read_text().splitlines()
    kept = [r["text"] for r in before if r["shop"] == "Mill Lane"]
    assert kept == [x for x in text if not x.startswith(("FILE;", "TOTAL;"))]


def test_training_rows_end_before_the_till_update():
    from breadrows import train

    _, _, days = train.training_rows()
    assert max(days) < maker.UPDATE.isoformat()


def test_shops_without_trouble_get_one_number_in_all_ways(page):
    results = [page.forecast(way)["shops"] for way in "ABC"]
    for shop in SHOPS[4:]:
        assert len({r[shop]["loaves"] for r in results}) == 1, shop


def test_plain_python_trees_give_the_numbers_of_scikit_learn():
    from breadrows import train

    rows, model = train.fit_for_comparison(2000)
    assert any(math.isnan(x) for row in rows for x in row)
    assert not all(math.isnan(x) for row in rows for x in row)
    exported = forest.Forest.load(maker.DATA / "model.json")
    for row, want in zip(rows, model, strict=True):
        assert abs(exported.predict(row) - want) <= 1e-9
