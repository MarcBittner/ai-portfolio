from finishcell import problems
from finishcell.data import NOTES
from finishcell.promote import promotion
from finishcell.tuning import verdict


def test_define_classes():
    d = {n["id"]: problems.define(n["text"]) for n in NOTES}
    assert d["n1"]["class"] == "surface_rough" and d["n1"]["status"] == "ready"
    assert d["n2"]["class"] == "burn_through"
    assert d["n5"]["class"] == "operator_handover" and d["n5"]["status"] == "measure_first"
    assert d["n7"]["status"] == "split_first"


def test_verdict_needs_enough_parts_and_worst_part():
    assert verdict("aluminum-casting", {}, [1.0, 1.0, 1.0])["verdict"] == "insufficient"
    assert verdict("aluminum-casting", {}, [1.0, 1.0, 1.0, 1.0, 1.7])["verdict"] == "fail"
    assert verdict("aluminum-casting", {}, [1.0, 1.0, 1.0, 1.0, 1.6])["verdict"] == "pass"


def test_promotion_decisions():
    p = {(d["material"], d.get("param")): d for d in promotion()}
    assert p[("aluminum-casting", "force_n")]["decision"] == "promote"
    assert p[("aluminum-casting", "force_n")]["sites"] == ["harbor-fab", "ridge-castings"]
    assert p[("carbon-composite", "force_n")]["decision"] == "stay_local"
    assert p[("steel-weld", None)]["decision"] == "stay_local"
