import json
import random
from pathlib import Path

import pytest

from boxsync import domain
from boxsync.domain import FEE, FREE_FROM, apply, fold, last_write_wins, quote, sample

CASES = json.loads((Path(__file__).parents[1] / "contract" / "cases.json").read_text())


def edit(n, sku, base, value, device="phone", field="qty", seen=None, box=1, answers=None):
    return {"type": "edit", "op_id": f"op-{n}", "device": device, "box": box, "sku": sku, "field": field,
            "base": base, "value": value, "price_seen": seen if seen is not None else sample()["catalog"][sku]["price"],
            "answers": answers}


def store(n, kind, sku, value):
    return {"type": kind, "op_id": f"op-{n}", "sku": sku, "value": value}


CUTOFF = {"type": "cutoff", "op_id": "cut"}


def outcomes(ops):
    state = sample()
    return state, [apply(state, op)["kind"] for op in ops]


@pytest.mark.parametrize("case", CASES["quotes"], ids=lambda c: c["name"])
def test_quote_agrees_with_the_shared_cases(case):
    assert (FREE_FROM, FEE) == (CASES["free_from"], CASES["fee"])
    state = {"catalog": {s: {"price": p} for s, p in case["prices"].items()},
             "lines": {s: {"qty": q, "price": p} for s, (q, p) in case["lines"].items()}}
    assert quote(state) == {k: case[k] for k in ("goods", "fee", "total", "to_free")}


def test_edits_to_different_lines_never_get_in_each_others_way():
    state, kinds = outcomes([edit(1, "sponges", 1, 0), edit(2, "hand", 2, 3, "laptop")])
    assert kinds == ["applied", "applied"]
    assert "sponges" not in state["lines"] and state["lines"]["hand"]["qty"] == 3


def test_two_devices_apart_show_two_totals():
    # Phone: 2 x 13.95 + 8.95 + 2 x 7.95 = 52.75. Laptop: 8.95 + 3 x 7.95 + 5.50 = 38.30.
    phone, _ = outcomes([edit(1, "detergent", 1, 2), edit(2, "sponges", 1, 0)])
    laptop, _ = outcomes([edit(1, "detergent", 1, 0, "laptop"), edit(2, "hand", 2, 3, "laptop")])
    assert (quote(phone)["total"], quote(laptop)["total"]) == (5275, 3830)


def test_the_second_edit_of_one_line_is_asked_about_and_changes_nothing():
    state = sample()
    apply(state, edit(1, "detergent", 1, 0, "laptop"))
    answer = apply(state, edit(2, "detergent", 1, 2))
    assert (answer["kind"], answer["theirs"]) == ("conflict", 0)
    assert "detergent" not in state["lines"]


def test_two_devices_that_want_the_same_thing_are_not_asked():
    assert outcomes([edit(1, "detergent", 1, 2, "laptop"), edit(2, "detergent", 1, 2)])[1] == ["applied", "applied"]


def test_an_edit_sent_twice_counts_once_and_gets_its_first_answer():
    state = sample()
    apply(state, edit(1, "hand", 2, 3))
    apply(state, edit(2, "hand", 3, 1))
    assert apply(state, edit(1, "hand", 2, 3))["kind"] == "applied"
    assert state["lines"]["hand"]["qty"] == 1


def test_one_id_with_two_contents_is_refused():
    state = sample()
    apply(state, edit(1, "hand", 2, 3))
    with pytest.raises(domain.Misuse):
        apply(state, edit(1, "hand", 2, 4))


def test_more_units_at_a_price_that_is_gone_are_asked_about_fewer_are_not():
    rise = store(9, "price", "detergent", 1595)
    state = sample()
    apply(state, rise)
    assert apply(state, edit(1, "detergent", 1, 2, seen=1395)) == {"kind": "price", "now": 1595}
    assert apply(state, edit(2, "detergent", 1, 2, seen=1595))["kind"] == "applied"
    assert state["lines"]["detergent"] == {"qty": 2, "price": 1595, "swap": False}
    state = sample()
    apply(state, rise)
    assert apply(state, edit(3, "detergent", 1, 0, seen=1395))["kind"] == "applied"


def test_the_box_is_charged_as_shown_after_a_price_rise_and_a_sell_out():
    # 2 x 13.95 + 8.95 + 3 x 7.95 = 60.70. Detergent now costs 15.95, lemon soap is gone, unscented costs 9.45.
    state, _ = outcomes([edit(1, "detergent", 1, 2), edit(2, "hand", 2, 3), edit(3, "sponges", 1, 0),
                         store(4, "price", "detergent", 1595), store(5, "stock", "dish", 0)])
    assert quote(state)["total"] == 6070
    receipt = apply(state, CUTOFF)["receipt"]
    assert receipt["total"] == receipt["shown"] == 6070
    dish = next(line for line in receipt["lines"] if line["sku"] == "dish")
    assert dish == {"sku": "dish", "ordered": 1, "sent": 0, "unit": 895, "missing": 0,
                    "swap": {"sku": "dish-plain", "sent": 1, "unit": 895}}


def test_a_shortage_on_our_side_does_not_bring_back_the_shipping_fee():
    # 13.95 + 8.95 + 15.90 = 38.80 ordered, free. Hand soap is gone: 22.90 is sent and shipping stays free.
    state, _ = outcomes([edit(1, "sponges", 1, 0), store(2, "stock", "hand", 0)])
    receipt = apply(state, CUTOFF)["receipt"]
    assert (receipt["shown"], receipt["fee"], receipt["total"]) == (3880, 0, 2290)


def test_a_customer_who_goes_below_the_limit_sees_the_fee_and_pays_it():
    state, _ = outcomes([edit(1, "detergent", 1, 0)])
    assert quote(state) == {"goods": 3035, "fee": 499, "total": 3534, "to_free": 465}
    assert apply(state, CUTOFF)["receipt"]["total"] == 3534


def test_an_item_ordered_directly_goes_before_the_same_item_as_a_swap():
    state, _ = outcomes([edit(1, "dish-plain", 0, 1), store(2, "stock", "dish", 0), store(3, "stock", "dish-plain", 1)])
    lines = {line["sku"]: line for line in apply(state, CUTOFF)["receipt"]["lines"]}
    assert lines["dish-plain"]["sent"] == 1
    assert (lines["dish"]["swap"], lines["dish"]["missing"]) == (None, 1)


def test_a_box_with_nothing_left_to_send_is_not_charged():
    state, _ = outcomes([edit(1, "detergent", 1, 0), edit(2, "hand", 2, 0), edit(3, "sponges", 1, 0),
                         edit(4, "dish", True, False, field="swap"), store(5, "stock", "dish", 0)])
    assert quote(state)["total"] == 895 + 499
    assert apply(state, CUTOFF)["receipt"]["total"] == 0


def test_an_edit_after_the_cutoff_leaves_the_sent_box_alone_and_can_go_to_the_next():
    state, kinds = outcomes([CUTOFF, edit(1, "hand", 2, 5)])
    assert kinds == ["packed", "late"]
    assert state["box"] == 2 and state["lines"]["hand"]["qty"] == 2
    assert apply(state, edit(2, "hand", 2, 5, box=2))["kind"] == "applied"


def test_the_next_box_starts_at_todays_prices():
    state, _ = outcomes([store(1, "price", "detergent", 1595), CUTOFF])
    assert state["lines"]["detergent"]["price"] == 1595


def test_a_swap_choice_for_an_item_that_is_gone_is_moot():
    _, kinds = outcomes([edit(1, "dish", 1, 0, "laptop"), edit(2, "dish", True, False, field="swap")])
    assert kinds == ["applied", "moot"]


def test_last_write_wins_on_the_same_evening():
    # The phone's late 2 beats the laptop's 0 unasked: 2 x 15.95 + 3 x 7.95 = 55.75, and the dish soap just is not there.
    ops = [edit(1, "detergent", 1, 0, "laptop"), edit(2, "hand", 2, 3, "laptop"), edit(3, "detergent", 1, 2),
           edit(4, "sponges", 1, 0), edit(5, "detergent", 0, 2, answers="op-3"), store(6, "price", "detergent", 1595),
           store(7, "stock", "dish", 0), CUTOFF]
    result = last_write_wins(ops)[0]
    assert result["total"] == 5575
    assert result["overwritten"] == [{"sku": "detergent", "was": 0, "by": "phone", "value": 2}]
    assert result["missing"] == [{"sku": "dish", "units": 1}]
    assert result["dearer"] == [{"sku": "detergent", "agreed": 1395, "charged": 1595}]


def test_nobody_is_charged_more_than_the_page_showed_whatever_happens():
    rng = random.Random(7)
    skus = list(sample()["catalog"])
    for _ in range(400):
        state = sample()
        for n in range(rng.randint(1, 25)):
            sku = rng.choice(skus)
            kind = rng.choice(["edit", "edit", "price", "stock", "swap"])
            now = state["lines"].get(sku, {"qty": 0, "swap": False})
            if kind == "edit":
                apply(state, edit(n, sku, now["qty"], rng.randint(0, 5), seen=state["catalog"][sku]["price"]))
            elif kind == "swap":
                apply(state, edit(n, sku, now["swap"], not now["swap"], field="swap"))
            else:
                apply(state, store(n, kind, sku, rng.randint(100, 3000) if kind == "price" else rng.randint(0, 4)))
        shown = quote(state)["total"]
        receipt = apply(state, CUTOFF)["receipt"]
        assert receipt["shown"] == shown and receipt["total"] <= shown


def test_the_journal_alone_rebuilds_the_box():
    ops = [edit(1, "hand", 2, 3), edit(2, "hand", 2, 9, "laptop"), store(3, "price", "hand", 900), CUTOFF, edit(4, "hand", 3, 1, box=2)]
    state = sample()
    for op in ops:
        apply(state, op)
    assert fold(ops) == state
