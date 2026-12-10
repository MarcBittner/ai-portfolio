from shop_day_board import core, shop
from shop_day_board.evaluate import TEXT_CASES, run


def test_release_cases_match_labels():
    res = run()
    assert res["overall"] == 1.0, [r for r in res["rows"] if not r["ok"]]


def test_board_and_text_checker_match_labels():
    b = run()["board"]
    assert b["orders"] == b["of_orders"] and b["texts"] == b["of_texts"], [r for r in b["rows"] if not r["ok"]]


def test_hand_checked_brake_estimate():
    t = shop.review(shop.BY_ID["RO-1041"])["totals"]
    assert t == {"labor": 24750, "parts": 23799, "supplies": 1237, "tax": 2065, "total": 51851}


def test_supplies_are_capped():
    t = shop.totals([{"id": "L1", "kind": "labor", "desc": "Engine swap", "hours": 12.0}])
    assert t["supplies"] == shop.SUPPLIES_CAP


def test_unapproved_work_blocks_and_bills_only_approved_lines():
    r = shop.review(shop.BY_ID["RO-1043"])
    assert r["status"] == "block" and [f["id"] for f in r["flags"]] == ["F1"]
    assert r["basis"] == "approved lines" and r["totals"]["total"] == 13349


def test_every_offline_text_passes_its_own_checker():
    for o in shop.ORDERS:
        res = shop.review(o)
        assert shop.verify_text(shop.offline_text(o, res), res)["valid"], o["id"]


def test_text_checker_rejects_invented_and_missing_total():
    res = shop.review(shop.BY_ID["RO-1041"])
    assert not shop.verify_text("About $520 total.", res)["valid"]
    assert not shop.verify_text("No price here.", res)["valid"]
    assert shop.verify_text("Total $518.51.", res)["valid"]


def test_all_text_labels_present():
    assert {t["valid"] for t in TEXT_CASES} == {True, False}


def test_unknown_release_fact_abstains():
    assert core.check({})["verdict"] == "needs-info"
