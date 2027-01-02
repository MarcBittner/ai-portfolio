import builtins
import pathlib

import pytest

from colorcheck import check, count, facts

SHIRT = facts.shirt()
SHOPS = facts.shops()
VOICE = facts.voice()
SOLID = ["Black", "White", "Navy"]
HEATHER = SOLID + ["Heather Grey"]
ASH = SOLID + ["Ash Grey"]


def one(text, shop="a", on_sale=HEATHER, field="line", color=None):
    rules = dict(SHOPS[shop])
    if color:
        rules["page_color"] = color
    piece = {"id": "x", "shop": shop, "field": field, "text": text}
    return check.check_page(SHIRT, rules, VOICE, on_sale, [piece], whole_page=False)[0]


def test_all_cotton_is_fine_for_solid_colors_and_stopped_with_a_heather():
    assert one("Made of 100% cotton.", on_sale=SOLID)["verdict"] == "fine"
    r = one("Made of 100% cotton.")
    assert r["verdict"] == "corrected"
    assert r["after"] == "Solid colors: 100% cotton. Heather Grey: 90% cotton, 10% polyester."
    assert "Heather Grey is 90% cotton, 10% polyester" in r["reasons"][0]


def test_same_words_get_two_verdicts_on_single_color_pages():
    assert one("Made of 100% cotton.", "b", color="Black")["verdict"] == "fine"
    r = one("Made of 100% cotton.", "b", color="Heather Grey")
    assert r["verdict"] == "corrected" and r["after"] == "90% cotton, 10% polyester."


def test_under_five_percent_is_other_fiber():
    r = one("Made of 100% cotton.", on_sale=ASH)
    assert "Ash Grey: 99% cotton, 1% other fiber." in r["after"]
    assert "polyester" not in r["after"]
    assert "other fiber" in " ".join(r["reasons"])


@pytest.mark.parametrize("on_sale", [HEATHER, ASH, SOLID + ["Safety Green"]])
@pytest.mark.parametrize("text", ["Made of 100% cotton.", "All cotton, soft from day one.",
                                  "Preshrunk, so it will not shrink.", "A 6 oz cloth."])
def test_a_correction_passes_the_check_again(on_sale, text):
    r = one(text, on_sale=on_sale)
    assert r["verdict"] == "corrected"
    assert one(r["after"], on_sale=on_sale)["verdict"] == "fine"


def test_a_title_never_carries_half_a_fabric_statement():
    r = one("Classic Tee, Midweight 100% Cotton, S to 3XL", field="title")
    assert r["verdict"] == "corrected"
    assert r["after"] == "Classic Tee, Midweight, S to 3XL"
    assert len(r["after"]) <= SHOPS["a"]["title_limit"]


def test_a_long_title_is_cut_to_the_limit():
    r = one("Classic Crew Neck T-Shirt, Midweight, Preshrunk, Ribbed Collar, Printed Neck Label, S to 3XL", field="title")
    assert r["verdict"] == "corrected" and len(r["after"]) <= 75


def test_an_unreadable_fabric_sentence_goes_to_the_person():
    assert one("Of every hundred parts of this cloth, ninety are cotton.")["verdict"] == "needs_you"


def test_unproven_claims():
    assert one("Moisture-wicking cloth keeps you dry at sport.")["verdict"] == "removed"
    assert one("The softest tee you can buy.")["verdict"] == "needs_you"


@pytest.mark.parametrize("text", ["Soft and easy to wear.", "Preshrunk, but may shrink up to 5% in length.",
                                  "Solid colors: 100% cotton. Heather Grey: 90% cotton, 10% polyester."])
def test_a_harmless_line_is_not_touched(text):
    r = one(text)
    assert r["verdict"] == "fine" and r["after"] == text


def test_a_missing_origin_is_added():
    piece = {"id": "x", "shop": "a", "field": "line", "text": "A soft tee."}
    r = check.check_page(SHIRT, SHOPS["a"], VOICE, HEATHER, [piece])[0]
    assert r["verdict"] == "corrected" and r["after"] == "A soft tee. Imported."


def test_no_shop_name_in_the_code():
    code = [p for p in pathlib.Path("src").rglob("*") if p.suffix in (".py", ".js", ".html")]
    assert code
    for path in code:
        text = path.read_text()
        for shop in SHOPS.values():
            assert shop["name"] not in text, path


def test_the_truth_file_is_not_read_by_the_checker(monkeypatch):
    real_open, real_read = builtins.open, pathlib.Path.read_text

    def guard(path):
        assert "truth" not in str(path)

    monkeypatch.setattr(builtins, "open", lambda p, *a, **k: guard(p) or real_open(p, *a, **k))
    monkeypatch.setattr(pathlib.Path, "read_text", lambda p, *a, **k: guard(p) or real_read(p, *a, **k))
    assert count.verdicts("build")
    for name in ("check.py", "reach.py", "correct.py", "reading.py", "facts.py"):
        assert "truth" not in real_read(pathlib.Path("src/colorcheck") / name)


def test_the_count_gives_the_same_result_twice():
    assert count.run("build") == count.run("build")


def test_a_fix_for_some_colors_keeps_their_name():
    r = one("Heathers are 90% cotton and 10% polyester.", on_sale=ASH)
    assert r["verdict"] == "corrected" and r["after"] == "Ash Grey: 99% cotton, 1% other fiber."
