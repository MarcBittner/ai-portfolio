import pytest

from pretax_bench import bench

B = bench.load()
WAYS = ("short", "found", "large", "cascade")


@pytest.mark.parametrize("way", WAYS)
def test_every_product_lands_in_one_place_and_every_mistake_has_one_cause(way):
    run = B.run(way)
    assert len(run["products"]) == 80
    assert run["right"] == sum(p["place"] == p["expected"] for p in run["products"])
    grouped = [n for group in run["mistakes"] for n in group["products"]]
    assert sorted(grouped) == sorted(p["number"] for p in run["products"] if p["place"] != p["expected"])


@pytest.mark.parametrize("way", ("found", "large", "cascade"))
def test_with_rule_text_no_verdict_stands_without_its_sentence(way):
    for number in range(1, 81):
        answer = B.answer(way, number)
        if answer["place"] != "person":
            assert answer["quote_found"]


def test_the_larger_model_is_asked_only_where_code_found_a_reason():
    run = B.run("cascade")
    sent = [p for p in run["products"] if p["sent_on"]]
    assert 0 < len(sent) < 80 and run["sent_on"] == len(sent)
    for p in run["products"]:
        chosen = B.answer("large" if p["sent_on"] else "found", p["number"])
        assert p["place"] == chosen["place"]


def test_the_cascade_pays_for_both_small_calls_and_the_larger_ones():
    small = B.run("found")["cost_per_1000"]
    assert small < B.run("cascade")["cost_per_1000"] < B.run("large")["cost_per_1000"]


def test_products_the_text_is_silent_on_are_at_least_six_and_show_who_guessed():
    silent = B.silent()
    assert len(silent["products"]) >= 6
    assert set(silent["guessed"]) == set(WAYS)


def test_the_eight_wearables_are_asked_with_and_without_the_new_answer():
    rows = B.run("large")["wearables"]
    assert len(rows) == 8 and any(r["before"] != r["after"] for r in rows)
    assert B.run("short")["wearables"] == []


def test_search_figure_counts_only_products_that_have_a_passage():
    search = B.run("found")["search"]
    assert search["with_passage"] + search["without"] == 80 and 0 < search["found"] <= search["with_passage"]


def test_comparison_uses_only_the_products_where_two_ways_differ():
    c = B.compare("found", "short")
    right = {w: {p["number"] for p in B.run(w)["products"] if p["place"] == p["expected"]} for w in ("found", "short")}
    assert c["only_first"] == len(right["found"] - right["short"])
    assert c["only_second"] == len(right["short"] - right["found"])
    assert c["verdict"] == ("too close to tell" if c["p"] >= 0.05 else "a real difference")


def test_expectations_are_held_or_missed_by_the_figures():
    for row in B.expectations():
        for claim in row["claims"]:
            assert claim["held"] in (True, False)
