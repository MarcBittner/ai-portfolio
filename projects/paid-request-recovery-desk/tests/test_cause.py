from world import healthy, join, lost, settings

from paidrequests.cause import shared_cause


def test_a_pair_is_found_when_neither_half_explains_the_breaks():
    # Broken: 4.12 AND a regional code (3). Healthy: 4.12 plain (4), 4.11 regional (3).
    w = join(*[lost(n) for n in (1, 2, 3)],
             *[healthy(n, target_lang="de") for n in (4, 5, 6, 7)],
             *[healthy(n, form_version="4.11") for n in (8, 9, 10)])
    c = shared_cause(w, settings())
    assert c["found"] and set(c["conditions"]) == {"form version is 4.12", "target language has a region or script code"}
    assert (c["broken_inside"], c["inside"], c["broken_outside"], c["outside"]) == (3, 3, 0, 7)


def test_unpaid_quotes_that_match_are_named_as_next():
    w = join(*[lost(n) for n in (1, 2, 3)], *[healthy(n, target_lang="de") for n in (4, 5, 6)],
             lost(20) | {"payments": []}, lost(21, target_lang="de") | {"payments": []})
    assert shared_cause(w, settings())["next"] == ["R-20"]


def test_breaks_with_nothing_in_common_give_no_cause():
    langs = ["de", "fr", "it"]
    w = join(*[lost(n, target_lang=langs[n - 1], form_version=f"4.{n}") for n in (1, 2, 3)],
             *[healthy(n + 3 * k, target_lang=langs[n - 1], form_version=f"4.{n}") for n in (1, 2, 3) for k in (1, 2, 3)])
    c = shared_cause(w, settings())
    assert not c["found"]


def test_under_three_breaks_is_too_few_to_call():
    c = shared_cause(join(lost(1), lost(2), healthy(3, target_lang="de")), settings())
    assert not c["found"] and "3" in c["why"]


def test_everything_broken_does_not_blame_one_field():
    c = shared_cause(join(*[lost(n) for n in (1, 2, 3, 4)]), settings())
    assert not c["found"] and "every" in c["why"].lower()
