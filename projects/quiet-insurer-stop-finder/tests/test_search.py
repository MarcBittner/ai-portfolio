"""Small cases worked out by hand for the search, and the rules for whose fault a rise is."""

import math
import re
from datetime import date

import pytest

from rulefinder import analyze, report, search, store, world


@pytest.fixture(scope="module")
def db():
    return store.load(world.page_world())


@pytest.fixture(scope="module")
def today(db):
    return report.core(db, report.TODAY)


def test_likelihood_ratio_by_hand():
    # 0 of 10 before, 5 of 5 after: one rate of 1/3 against two rates that explain the bills exactly
    by_hand = -(5 * math.log(1 / 3) + 10 * math.log(2 / 3))
    assert search.stat(0, 10, 5, 5) == pytest.approx(by_hand)
    assert search.stat(5, 10, 0, 10) == 0.0  # a fall does not count


def test_best_start_day():
    series = [(f"d{i:02d}", 1, int(i >= 12)) for i in range(20)]
    assert search.best(series)["day"] == "d12"


def test_shuffles_add_one_above_and_below():
    series = [(f"d{i:02d}", 1, int(i >= 20)) for i in range(30)]
    top = search.best(series)
    assert search.p_value(series, top["stat"], "x", shuffles=99) == pytest.approx(1 / 100)
    assert search.p_value(series, 1.0, "x") == 1.0  # hopeless: not shuffled


def test_shuffled_answers_are_rarely_as_good_only_when_there_is_a_change():
    flat = [(f"d{i:02d}", 2, i % 2) for i in range(30)]
    assert search.p_value(flat, search.HOPELESS, "flat") > 0.2


def test_benjamini_hochberg_by_hand():
    # limits are 0.0125, 0.025, 0.0375, 0.05; the third passes, so the two before it pass with it
    p = {"a": 0.01, "b": 0.03, "c": 0.036, "d": 0.9}
    assert search.benjamini_hochberg(p) == {"a", "b", "c"}
    assert search.benjamini_hochberg({"a": 0.04, "b": 0.9}) == set()


def test_the_insurer_change_is_found_from_the_answers(today):
    f = today["finding"]
    assert (f["insurer"], f["test"], f["reason"], f["since"]) == ("Harbor Mutual", "T-118", 197, "2026-10-19")


def test_our_own_fault_never_blames_an_insurer(db, today):
    assert today["ours"]["insurers"] == ["Cedar Plain Health", "Lantern Row", "Northfield Assurance"]
    assert "Millbrook" in today["ours"]["text"] and "November 9" in today["ours"]["text"]
    assert [e["addition"] for e in today["ours"]["examples"]] == ["K7", "(empty)"]
    looks = analyze.findings(db, report.TODAY, n=report.rules()["n"], margin=0)["looks"]
    assert [i for i in looks if i["passed"] and not i["ours"] and i["reason"] == 4] == []


def test_money_is_what_was_agreed_to_and_never_the_price_billed(db, today):
    f = today["finding"]
    assert 39_000 < f["each"] < 43_000  # the price on the bill is 90,200 cents
    assert f["cents"] == f["each"] * f["bills"] and f["cents"] >= analyze.LIMIT_CENTS
    refused = [b for b in today["bills"] if b["answer"] == "refused"]
    assert len(refused) == f["bills"] and len(today["bills"]) - len(refused) == f["open"]


def test_the_first_monday_offers_no_note(db):
    early = report.core(db, "2026-11-02")
    assert early["note"] is None and early["finding"] is None and early["bills"] == []
    assert early["headline"].startswith("Nothing to tell the client yet.")


def test_every_number_and_date_in_the_note_is_in_the_result(today):
    f, note = today["finding"], today["note"]
    known = {f"{f['bills']:,}", f"{f['open']:,}", f"{f['cents'] // 100:,}", str(date.fromisoformat(f["since"]).day)}
    assert set(re.findall(r"\d[\d,]*\d|\d", note)) <= known
    assert report.long_day(f["since"]) in note
    assert len(note.split()) <= 110
    assert "has not told us" in note


def test_the_shown_sql_is_the_query_that_made_the_list(db, today):
    rows = db.execute(today["sql"]).fetchall()
    assert len(rows) == len(today["bills"])
