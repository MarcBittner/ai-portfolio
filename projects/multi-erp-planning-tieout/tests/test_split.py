"""Splitting a family total down to SKUs. Every expected number was worked out by hand."""

import pytest
from helpers import cells, jde, mix, run

from tieout.models import MixBasis, State

# Three equal histories: 100 / 3 leaves one each over. It goes to the first SKU.
EVEN = mix("J-A,401,10,1000", "J-B,401,10,1000", "J-C,401,10,1000")


def by_sku(result, field, **want):
    out = {}
    for g in cells(result, **want):
        out[g["sku"]] = out.get(g["sku"], 0) + g[field]
    return out


def test_left_over_each_and_cent_are_placed_not_lost():
    r = run({"jde": (jde("26,7,SOP,401,100,10001"), 1, 100, 10001), "jde_mix": (EVEN, 3, 30, 3000)})
    assert by_sku(r, "units") == {"A": 34, "B": 33, "C": 33}
    # 10001 / 3 = 3333 rest 2: the first two SKUs take a cent each.
    assert by_sku(r, "usd_cents") == {"A": 3334, "B": 3334, "C": 3333}


def test_a_credit_splits_like_a_sale_with_the_sign_turned():
    r = run({"jde": (jde("26,7,SOP,401,-100,-10001"), 1, -100, -10001), "jde_mix": (EVEN, 3, 30, 3000)})
    assert by_sku(r, "units") == {"A": -34, "B": -33, "C": -33}
    assert sum(by_sku(r, "usd_cents").values()) == -10001


def test_dollars_follow_dollar_history_so_the_5_litre_keeps_its_price():
    # History: A 300 each for $300, B 100 each for $400. Units split 3:1, dollars 3:4.
    m = mix("J-A,401,300,30000", "J-B,401,100,40000")
    r = run({"jde": (jde("26,7,SOP,401,1000,175000"), 1, 1000, 175000), "jde_mix": (m, 2, 400, 70000)})
    assert by_sku(r, "units") == {"A": 750, "B": 250}
    assert by_sku(r, "usd_cents") == {"A": 75000, "B": 100000}  # $1.00 and $4.00 an each


def test_returns_in_history_never_make_a_negative_share():
    m = mix("J-A,401,100,10000", "J-B,401,-5,-2000")
    r = run({"jde": (jde("26,7,SOP,401,50,5000"), 1, 50, 5000), "jde_mix": (m, 2, 95, 8000)})
    assert by_sku(r, "units") == {"A": 50}


def test_calendar_months_split_a_fiscal_period_by_working_days():
    # P7 is 29 June to 26 July 2026: 20 working days, 2 of them in June.
    m = mix("J-A,401,10,1000")
    files = {"jde": (jde("26,7,SOP,401,1000,100000"), 1, 1000, 100000), "jde_mix": (m, 1, 10, 1000)}
    r = run(files, State(calendar="month"))
    assert by_sku(r, "units", period="2026-06") == {"A": 100}
    assert by_sku(r, "units", period="2026-07") == {"A": 900}
    assert by_sku(run(files), "units", period="P7") == {"A": 1000}


def test_one_unmapped_item_in_the_history_holds_the_whole_family_row():
    m = mix("J-A,401,80,8000", "J-X,401,20,2000")
    from helpers import im, world

    w = world()
    w["item_master"].append(im("jde", "J-X", "EA", 1, "SOP"))
    r = run({"jde": (jde("26,7,SOP,401,100,10000"), 1, 100, 10000), "jde_mix": (m, 2, 100, 10000)}, masters=w)
    assert r.gold == []
    assert [(e["kind"], e["item"], e["usd_cents"]) for e in r.exceptions] == [("mix_item", "J-X", 10000)]


def test_no_history_is_held_until_someone_chooses_a_basis():
    # Customer 402 has no history. 401 is in the same channel (3 A : 1 B), 403 is another channel (all C).
    m = mix("J-A,401,75,7500", "J-B,401,25,10000", "J-C,403,100,20000")
    files = {"jde": (jde("26,7,SOP,402,200,30000"), 1, 200, 30000), "jde_mix": (m, 3, 200, 37500)}
    held = run(files)
    assert held.gold == [] and held.exceptions[0]["kind"] == "mix"
    channel = run(files, State(decisions=[MixBasis(customer="C2", family="Soap", basis="channel")]))
    assert by_sku(channel, "units") == {"A": 150, "B": 50}
    everyone = run(files, State(decisions=[MixBasis(customer="C2", family="Soap", basis="all")]))
    assert by_sku(everyone, "units") == {"A": 75, "B": 25, "C": 100}


@pytest.mark.parametrize("qty", [1, 2, 7, 99_999, -13])
def test_the_split_always_adds_back_up(qty):
    m = mix("J-A,401,7,911", "J-B,401,11,3300", "J-C,401,13,2700")
    r = run(
        {"jde": (jde(f"26,8,SOP,401,{qty},{qty * 3}"), 1, qty, qty * 3), "jde_mix": (m, 3, 31, 6911)},
        State(calendar="month"),
    )
    assert sum(g["units"] for g in r.gold) == qty
    assert sum(g["usd_cents"] for g in r.gold) == qty * 3
