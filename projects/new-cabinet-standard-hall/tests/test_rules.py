import itertools
import re
from pathlib import Path

import pytest

from hallstd import calc, change, hall, sample, second, sites, view

A, B, C = (hall.CABINETS[k] for k in "ABC")


def changed(cab):
    return {k for k, v in calc.study(cab)["sizes"].items() if v != hall.REV7[k]}


def test_todays_cabinet_changes_nothing():
    assert changed(hall.TODAY) == set()
    assert calc.fits(hall.TODAY) == 48


def test_same_power_different_equipment():
    assert changed(B) == {"tap", "busway", "ups", "generator", "transformer", "cdu", "pipe", "floor"}
    assert changed(C) == {"tap", "busway", "ups", "generator", "transformer", "pipe", "air"}
    assert changed(A) == {"tap", "busway", "ups", "transformer", "pipe"}


def test_worst_power_unit_not_the_average():
    # uneven rows: pairs AB, CD, AC, BD, AD, BC
    kw, lost, carrier = calc.worst_unit((800, 100, 100, 100, 100, 100), 0)
    # lose B: A takes all of row AB (800) and half of AC and AD
    assert (kw, sorted((lost, carrier))) == (900, ["A", "B"])
    assert kw > sum((800, 100, 100, 100, 100, 100)) / 4


def test_plant_load_is_split_over_the_three_units_left():
    kw, _, _ = calc.worst_unit((480,) * 6, 148)
    assert kw == pytest.approx(960 + 148 / 3)


@pytest.mark.parametrize("cab", [B, C])
def test_generator_fails_only_in_the_second_round(cab):
    study = calc.study(cab)
    first = study["rounds"][0]
    assert round(first["need"]["generator"] * 0.9) == 1611
    assert "generator" not in first["changes"]
    assert "generator" in study["rounds"][1]["changes"]
    assert study["chain_only"] == ["generator"]
    assert study["sizes"]["generator"] == 2000


def test_the_chain_always_ends():
    for kw, share, kg in itertools.product(range(5, 405, 40), (0.0, 0.5, 1.0), (500, 5000)):
        result = calc.size_hall(hall.cabinet(kw, share, 32, kg))
        assert len(result["rounds"]) <= 30
        assert result["rounds"][-1]["changes"] == {}


def test_no_size_large_enough_gives_a_number_and_no_size():
    study = calc.study(hall.cabinet(160, 0.7, 32, 1400))
    assert study["none"]
    for key in study["none"]:
        assert study["sizes_at_48"][key] is None
    assert 0 < study["cabinets"] < 48
    assert not calc.size_hall(hall.cabinet(160, 0.7, 32, 1400), study["cabinets"])["none"]
    assert calc.fits(hall.cabinet(60, 0.8, 32, 9000)) == 0


def test_four_inch_pipe_carries_972_kw():
    assert int(calc.pipe_limit(4)) == 972
    assert int(calc.pipe_limit(3)) == 547


def test_south_floor_stops_cabinet_b_and_power_would_too():
    south = sites.lines(B)["south"]
    assert south["cabinets"] == 0
    assert south["stopped_by"] == ["floor"]
    assert south["floor_aside"] == {"kept_cooling": 30, "new_cooling": 28}
    assert south["kind"] == "exception"


def test_west_is_never_changed():
    for cab in (A, B, C):
        west = sites.lines(cab)["west"]
        assert west["sizes"] == hall.REV7 and west["cabinets"] == 48 and west["orders"] == []


def test_east_orders_are_late_by_the_lead_time():
    orders = {o["type"]: o for o in sites.lines(B)["east"]["orders"]}
    assert set(orders) == {"generator", "transformer"}
    assert all(o["weeks_late"] > 0 for o in orders.values())
    assert {o["type"] for o in sites.lines(A)["east"]["orders"]} == {"transformer"}


def signed(state, request, **other):
    body = {"number": request["number"], "fingerprint": request["fingerprint"],
            "figures": dict(request["figures"]), "decision": "approve", "signer": "head"}
    return body | other


def test_author_cannot_approve():
    state = change.fresh()
    request = change.draw_up(state, "B")
    with pytest.raises(change.Refused, match="drew it up"):
        change.decide(state, signed(state, request, signer="author"))
    assert change.decide(state, signed(state, request))["status"] == "approved"


def test_sent_back_needs_a_reason():
    state = change.fresh()
    request = change.draw_up(state, "B")
    for reason in ("", "   ", None, 7, "x" * 301):
        with pytest.raises(change.Refused):
            change.decide(state, signed(state, request, decision="send_back", reason=reason))
    done = change.decide(state, signed(state, request, decision="send_back", reason="Check the floor."))
    assert done["status"] == "sent back"


def test_a_changed_figure_after_approval_is_refused():
    state = change.fresh()
    request = change.draw_up(state, "B")
    change.decide(state, signed(state, request))
    other = signed(state, request)
    other["figures"]["kw"] = 121
    with pytest.raises(change.Refused, match="new request"):
        change.decide(state, other)
    with pytest.raises(change.Refused):
        change.decide(state, signed(state, request, fingerprint="0" * 64))
    assert change.draw_up(state, "C")["number"] != request["number"]


def test_same_input_same_fingerprint():
    one, two = change.draw_up(change.fresh(), "B"), change.draw_up(change.fresh(), "B")
    assert one["fingerprint"] == two["fingerprint"]
    assert one["fingerprint"] != change.draw_up(change.fresh(), "C")["fingerprint"]


def test_second_calculation_agrees_on_the_three():
    for cab in (hall.TODAY, A, B, C):
        study, other = calc.study(cab), second.solve(cab)
        assert other["cabinets"] == study["cabinets"]
        assert other["sizes"] == study["sizes"]


def test_rows_chosen_are_as_good_as_any_of_all_arrangements():
    best = {}
    for rows in itertools.product(range(9), repeat=6):
        n = sum(rows)
        key = (calc.worst_unit(rows, 0)[0], max(rows))
        low = best.get(n, (99, 99))
        best[n] = (min(low[0], key[0]), min(low[1], key[1]))
    for n in range(49):
        rows = calc.best_rows(n)
        assert (calc.worst_unit(rows, 0)[0], max(rows)) == best[n]


def test_the_ten_worked_by_hand():
    text = (Path(__file__).parent / "hand_worked.txt").read_text()
    found = re.findall(r"^Cabinet (\d+):.*?Result: (\d+) cabinets, changes: ([a-z, ]+)$", text, re.MULTILINE | re.DOTALL)
    assert len(found) == 10
    for number, cabinets, changes in found:
        cab = sample.cabinets()[int(number) - 1]
        study = calc.study(cab)
        wanted = [] if changes == "none" else changes.split(", ")
        assert (study["cabinets"], study["changed"]) == (int(cabinets), wanted), number
        assert second.solve(cab)["cabinets"] == int(cabinets)


def test_the_two_calculations_agree_on_all_sixty():
    counted = sample.count()
    assert (counted["agree"], counted["disagree"]) == (60, [])


def test_a_disagreement_is_shown(monkeypatch):
    sample.count.cache_clear()

    def wrong(cab):
        return {"cabinets": -1, "sizes": {}}

    monkeypatch.setattr(second, "solve", wrong)
    counted = sample.count()
    sample.count.cache_clear()
    assert counted["agree"] == 0 and len(counted["disagree"]) == 60


def test_the_sums_end_on_the_figures_in_the_table():
    rows = {r["key"]: r for r in view.type_rows(hall.CABINETS["B"], calc.study(hall.CABINETS["B"]))}
    assert "rounded up to 1,990 kW" in " ".join(rows["ups"]["sum"])
    assert "cabinets 5,760 kW, pumps 160 kW, fans 48 kW" in " ".join(rows["generator"]["sum"])
