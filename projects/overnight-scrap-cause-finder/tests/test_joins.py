from datetime import timedelta

from scrapcause.formula import area, wall_from
from scrapcause.gather import gather


def test_formula_gives_the_thick_wall():
    assert round(area(2.0, 0.25), 3) == 1.374
    assert round(wall_from(2.0, area(2.0, 0.25) * 18.0, 16.9), 3) == 0.269


def test_only_the_released_procedure_for_this_order_is_reachable(service):
    for missing in (None, "log"):
        g = gather(service.db, "C01", missing)
        procs = [x for x in g.read if x["record"] == "procedure"]
        assert procs and {x["doc"] for x in procs} == {("EX-114", "C")}
        text = " ".join(x["text"] for x in g.sent)
        assert "17.4" not in text and "EX-117" not in text and "EX-201" not in text


def test_the_two_clocks_are_joined_so_the_change_comes_before_the_rise(service):
    g = gather(service.db, "C01", None)
    assert g.facts["change_at"] < g.facts["rise_at"]
    assert g.facts["rise_at"] - g.facts["change_at"] <= timedelta(minutes=15)
    row = next(x for x in g.read if x["record"] == "log" and x["at"] == g.facts["rise_at"])
    assert "T21:" in row["text"] and row["when"].endswith("22:45")


def test_the_case_comes_out_of_the_records(service):
    f = gather(service.db, "C01", None).facts
    assert (f["speed_before"], f["speed_now"], f["released"]) == (16.9, 16.9, 18.0)
    assert 2.5 < f["scrap_before"] < 3.5 and 11 < f["scrap_after"] < 13
    assert abs(f["wall_after"] - 0.269) < 0.001 and f["predicted_wall"] == 0.269
    assert f["line2_same_lot_scrap"] < 4 and abs(f["melt_change"]) < 2


def test_a_missing_record_is_not_read(service):
    for missing, record in (("log", "log"), ("order", "order"), ("procedure", "procedure")):
        g = gather(service.db, "C01", missing)
        assert not [x for x in g.read if x["record"] == record]
