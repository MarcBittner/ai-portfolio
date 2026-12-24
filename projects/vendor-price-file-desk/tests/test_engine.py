"""Every expected figure here was worked out by hand; the working is beside it."""

from decimal import Decimal as D

import pytest

from pricefile.engine import Limits, Product, Saved, Terms, check, price_steps

TERMS = Terms(markup=D("2.10"), sales={"Kelda": 20})


def item(sku: str, cost: str, **extra: object) -> Product:
    base: dict = {"name": f"Rug {sku}", "collection": "Aster", "freight": D("10.00"), "map": None, "units30": 10}
    base |= extra
    old = price_steps(D(cost), 1, base["freight"], base["map"], base["collection"], TERMS)
    return Product(sku=sku, cost=D(cost), price=base.pop("price", old.price), **base)


# Ten products at 100, 110 ... 190. Drop ship rises 4% on the last six and holds on the first four.
CATALOG = [item(f"R{i}", str(100 + 10 * i)) for i in range(10)]
RISE = {f"R{i}": D(100 + 10 * i) * (D("1.04") if i >= 4 else 1) for i in range(10)}
HEADER = ["Item No", "Description", "Stocking Dealer", "Drop Ship", "MAP", "Carton Qty"]
SAVED = Saved(cost="Dealer Cost", basis={})


def grid(rows: dict[str, list[str]] | None = None, header: list[str] = HEADER) -> list[list[str]]:
    body = {s: [s, f"Rug {s}", f"{c * D('0.88'):.2f}", f"{c:.2f}", "", "1"] for s, c in RISE.items()}
    body |= rows or {}
    return [["PRICE LIST", "", "", "", "", ""], header, *[r for r in body.values() if r]]


def row(result, sku: str):
    return next(r for r in result.rows if r.sku == sku)


def question(result, qid: str):
    return next((q for q in result.questions if q.id == qid), None)


def test_price_steps_by_hand():
    # 84.00 a carton of 2 is 42.00 each, +10 freight = 52.00, x2.10 = 109.20, next dollar ending in 9 = 119
    s = price_steps(D("84.00"), 2, D("10.00"), None, "Aster", TERMS)
    assert (s.cost, s.landed, s.marked, s.list, s.price) == (D("42.00"), D("52.00"), D("109.20"), D(119), D(119))
    # margin (119 - 52) / 119 = 56.3%
    assert s.margin == D("56.3")


def test_sale_never_goes_below_map():
    # landed 110, marked 231.00, list 239, 20% off = 191.20, next 9 = 199
    assert price_steps(D(100), 1, D(10), None, "Kelda", TERMS).price == D(199)
    # MAP 225 beats the sale: next dollar ending in 9 is 229
    assert price_steps(D(100), 1, D(10), D(225), "Kelda", TERMS).price == D(229)
    # MAP above the marked-up cost lifts the list price too: 250 becomes 259, 20% off is 207.20, MAP 250 wins, 259
    s = price_steps(D(100), 1, D(10), D(250), "Kelda", TERMS)
    assert (s.list, s.price) == (D(259), D(259))


def test_a_price_already_ending_in_nine_stays():
    # landed 90, x2.10 = 189.00
    assert price_steps(D(80), 1, D(10), None, "Aster", TERMS).price == D(189)


def test_renamed_cost_column_is_a_question_answered_by_exact_matches():
    r = check(grid(), CATALOG, TERMS, SAVED)
    q = question(r, "cost")
    assert q.open and q.recommended == "Drop Ship"
    by = {c.name: c for c in q.columns}
    assert (by["Drop Ship"].same, by["Stocking Dealer"].same) == (4, 0)
    assert by["Drop Ship"].median == D("1.040")
    assert not r.ready


def test_the_other_column_changes_the_prices_and_the_money():
    right = check(grid(), CATALOG, TERMS, SAVED, answers={"cost": "Drop Ship"})
    wrong = check(grid(), CATALOG, TERMS, SAVED, answers={"cost": "Stocking Dealer"})
    assert right.ready and wrong.ready
    # R0: 100+10=110 x2.10=231 -> 239, unchanged. Stocking: 88+10=98 x2.10=205.80 -> 209
    assert (row(right, "R0").price, row(right, "R0").state) == (D(239), "same")
    assert (row(wrong, "R0").price, row(wrong, "R0").state) == (D(209), "change")
    q = question(right, "cost")
    stocking = next(c for c in q.columns if c.name == "Stocking Dealer")
    gap = sum(10 * (row(right, p.sku).price - row(wrong, p.sku).price) for p in CATALOG)
    assert stocking.sales30_gap == -gap and gap > 0


def test_same_header_with_a_new_meaning_is_caught():
    """The header still says what it said last month, but the column now holds another price."""
    header = ["Item No", "Description", "Dealer Cost", "Drop Ship", "MAP", "Carton Qty"]
    q = question(check(grid(header=header), CATALOG, TERMS, SAVED), "cost")
    assert q.open and q.recommended == "Drop Ship"


def test_known_column_that_still_fits_asks_nothing():
    header = ["Item No", "Description", "Stocking Dealer", "Dealer Cost", "MAP", "Carton Qty"]
    r = check(grid(header=header), CATALOG, TERMS, SAVED)
    assert not [q for q in r.questions if q.open]
    assert r.ready


def cartons() -> tuple[list[Product], list[list[str]]]:
    """Runners (cartons of 2) switch to a carton price. Mats (cartons of 6) stay priced each."""
    runners = [item(f"N{i}", "60") for i in range(4)]
    mats = [item(f"M{i}", "15") for i in range(4)]
    extra = {p.sku: [p.sku, "", "110.00", "124.80", "", "2"] for p in runners}  # 60 x 1.04 x 2
    extra |= {p.sku: [p.sku, "", "13.20", "15.00", "", "6"] for p in mats}
    return CATALOG + runners + mats, grid(extra)


def test_carton_price_is_found_per_carton_size():
    catalog, g = cartons()
    r = check(g, catalog, TERMS, SAVED, answers={"cost": "Drop Ship"})
    q = question(r, "carton")
    assert q.open and q.recommended == {"2": "carton", "6": "each"}
    assert row(r, "N0").cost == D("62.40")
    assert row(r, "M0").cost == D("15.00")


def test_wrong_carton_answer_is_held_not_loaded():
    catalog, g = cartons()
    r = check(g, catalog, TERMS, SAVED, answers={"cost": "Drop Ship", "carton": {"2": "each", "6": "carton"}})
    assert row(r, "N0").state == "hold" and row(r, "N0").reason == "cost_move"
    assert row(r, "M0").state == "hold"  # 15 / 6 = 2.50 a mat


def test_saved_carton_answer_is_tested_again_next_month():
    catalog, g = cartons()
    ok = check(g, catalog, TERMS, Saved("Drop Ship", {"2": "carton", "6": "each"}))
    assert ok.ready and not question(ok, "carton").open
    stale = check(g, catalog, TERMS, Saved("Drop Ship", {"2": "each", "6": "each"}))
    assert question(stale, "carton").open and not stale.ready


def test_typo_duplicate_and_missing_cost_are_held():
    g = grid({"R5": ["R5", "", "137", "15.60", "", "1"], "R6": ["R6", "", "", "CALL", "", "1"]})
    g.append(["R7", "", "150", "199.00", "", "1"])
    r = check(g, CATALOG, TERMS, SAVED, answers={"cost": "Drop Ship"})
    assert {s: row(r, s).reason for s in ("R5", "R6", "R7")} == {
        "R5": "cost_move", "R6": "no_cost", "R7": "two_costs"}
    assert all(row(r, s).price == next(p.price for p in CATALOG if p.sku == s) for s in ("R5", "R6", "R7"))


def test_typed_cost_releases_a_held_row():
    g = grid({"R5": ["R5", "", "137", "15.60", "", "1"]})
    r = check(g, CATALOG, TERMS, SAVED, answers={"cost": "Drop Ship"}, typed={"R5": D("156.00")})
    # 156 + 10 = 166, x2.10 = 348.60 -> 349
    assert (row(r, "R5").state, row(r, "R5").cost, row(r, "R5").price) == ("change", D("156.00"), D(349))


def test_limits_change_the_advice():
    a = {"cost": "Drop Ship"}
    # R9 goes 190 -> 228, x1.20. Against the file's usual x1.04 that is 15.4% more.
    g = grid({"R9": ["R9", "", "200.64", "228.00", "", "1"]})
    assert row(check(g, CATALOG, TERMS, SAVED, answers=a), "R9").state == "change"
    r = row(check(g, CATALOG, TERMS, SAVED, answers=a, limits=Limits(move=15)), "R9")
    assert (r.state, r.reason) == ("hold", "cost_move")
    # R4: 145.60 + 10 = 155.60, x2.10 = 326.76 -> 329, margin 173.40 / 329 = 52.7%
    assert row(check(g, CATALOG, TERMS, SAVED, answers=a, limits=Limits(margin=53)), "R4").reason == "thin_margin"
    assert row(check(g, CATALOG, TERMS, SAVED, answers=a, limits=Limits(margin=52)), "R4").state == "change"


def test_a_cost_that_did_not_move_is_never_held():
    r = check(grid(), CATALOG, TERMS, SAVED, answers={"cost": "Drop Ship"}, limits=Limits(move=1, margin=90))
    assert [row(r, f"R{i}").state for i in range(4)] == ["same"] * 4


def test_a_retail_column_taken_for_cost_is_held_whole():
    g = [[*r, "MSRP" if i == 1 else f"{float(r[3]) * 3:.2f}" if i > 1 else ""] for i, r in enumerate(grid())]
    r = check(g, CATALOG, TERMS, SAVED, answers={"cost": "MSRP"})
    assert r.summary.held == 10


def test_lost_zeros_come_back_only_when_one_sku_fits():
    catalog = [*CATALOG, item("0048213", "100"), item("12E04", "100"), item("31E05", "100"), item("310E4", "100")]
    g = grid({
        "a": ["48213", "", "88", "100.00", "", "1"],
        "b": ["1.20E+05", "", "88", "100.00", "", "1"],
        "c": ["3.10E+06", "", "88", "100.00", "", "1"],
    })
    r = check(g, catalog, TERMS, SAVED, answers={"cost": "Drop Ship"})
    assert row(r, "0048213").file_sku == "48213" and row(r, "0048213").state == "same"
    assert row(r, "12E04").file_sku == "1.20E+05"
    lost = next(x for x in r.rows if x.file_sku == "3.10E+06")
    assert (lost.state, lost.reason, lost.sku) == ("hold", "sku_unclear", "3.10E+06")
    assert {row(r, "31E05").state, row(r, "310E4").state} == {"missing"}


def test_short_sku_is_unclear_when_the_long_one_also_exists():
    catalog = [*CATALOG, item("0048213", "100"), item("48213", "300")]
    g = grid({"a": ["48213", "", "88", "100.00", "", "1"]})
    r = check(g, catalog, TERMS, SAVED, answers={"cost": "Drop Ship"})
    assert next(x for x in r.rows if x.file_sku == "48213").reason == "sku_unclear"


def test_missing_rows_are_kept_unless_the_email_ends_the_collection():
    catalog = [*CATALOG, *[item(f"T{i}", "50", collection="Tessel") for i in range(3)], item("K1", "50")]
    g = grid({"T0": ["T0", "", "44", "50.00", "", "1"]})  # one Tessel rug is still in the file
    r = check(g, catalog, TERMS, SAVED, answers={"cost": "Drop Ship"}, ended=["Tessel"])
    q = question(r, "missing")
    assert q.open and q.named == 2 and q.unexplained == 1 and q.still_listed == ["T0"]
    done = check(g, catalog, TERMS, SAVED, answers={"cost": "Drop Ship", "missing": "stop"}, ended=["Tessel"])
    assert [row(done, s).state for s in ("T0", "T1", "T2", "K1")] == ["same", "stop", "stop", "missing"]
    kept = check(g, catalog, TERMS, SAVED, answers={"cost": "Drop Ship", "missing": "keep"}, ended=["Tessel"])
    assert row(kept, "T1").state == "missing" and kept.ready


def test_map_that_jumps_is_held():
    catalog = [item("P1", "100", map=D(200)), *CATALOG]
    g = grid({"P1": ["P1", "", "88", "100.00", "2,000.00", "1"]})
    assert row(check(g, catalog, TERMS, SAVED, answers={"cost": "Drop Ship"}), "P1").reason == "map_move"


def test_first_map_far_above_todays_price_is_held():
    # R0 sells at 239 and never had a MAP. 299 is 25.1% above that, 298 is 24.7% above.
    a = {"cost": "Drop Ship"}
    g = grid({"R0": ["R0", "", "88", "100.00", "299.00", "1"]})
    assert row(check(g, CATALOG, TERMS, SAVED, answers=a), "R0").reason == "map_move"
    g = grid({"R0": ["R0", "", "88", "100.00", "298.00", "1"]})
    assert row(check(g, CATALOG, TERMS, SAVED, answers=a), "R0").price == D(299)


def test_same_cost_twice_with_another_carton_or_map_is_held():
    a = {"cost": "Drop Ship", "carton": {"2": "carton"}}
    g = [*grid(), ["R0", "", "88", "100.00", "", "2"], ["R1", "", "96.80", "110.00", "250.00", "1"]]
    r = check(g, CATALOG, TERMS, SAVED, answers=a)
    assert (row(r, "R0").reason, row(r, "R1").reason) == ("two_cartons", "two_maps")
    assert "different carton quantities" in r.ask_vendor and "different MAPs" in r.ask_vendor
    # Typing the cost of one settles the carton, not the MAP.
    r = check(g, CATALOG, TERMS, SAVED, answers=a, typed={"R0": D(100), "R1": D(110)})
    assert (row(r, "R0").state, row(r, "R1").reason) == ("same", "two_maps")


def test_unknown_sku_is_listed_as_new_and_changes_nothing():
    g = grid({"Z": ["ZZ-9", "New rug", "88", "100.00", "", "1"]})
    r = check(g, CATALOG, TERMS, SAVED, answers={"cost": "Drop Ship"})
    assert row(r, "ZZ-9").state == "new" and r.summary.new == 1


@pytest.mark.parametrize(("bad", "says"), [
    ([], "empty"),
    ([["a", "b"], ["x", "1"], ["y", "2"]], "SKU"),
    ([["Item No"], ["R0"], ["R1"]], "price"),
])
def test_files_that_cannot_be_read_say_why(bad, says):
    with pytest.raises(ValueError, match=says):
        check(bad, CATALOG, TERMS, SAVED)


def test_answer_that_is_not_a_column_is_refused():
    with pytest.raises(ValueError, match="no column"):
        check(grid(), CATALOG, TERMS, SAVED, answers={"cost": "Nope"})
