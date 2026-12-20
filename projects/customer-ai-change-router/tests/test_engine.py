import pytest

from change_router import engine, evaluate
from change_router.data import REQUESTS


@pytest.mark.parametrize("req", REQUESTS, ids=[r["id"] for r in REQUESTS])
def test_route_matches_label(req):
    assert engine.analyse(req)["route"] == req["expected"]


def test_model_change_blocks_switch_on():
    a = engine.one("tuned-ranker")
    assert any("Model-risk" in b for b in a["blocking"])


def test_core_change_requires_flag_check():
    assert any("flag `approval-step`" in b for b in engine.one("approval-step")["blocking"])


def test_customer_module_gets_owner_check_not_blocking():
    c = [c for c in engine.one("board-report")["checks"] if "owner" in c["check"]][0]
    assert not c["blocking"]


def test_readability_flags_jargon_and_long_sentences():
    assert not engine.readability("We add a feature flag.")["plain"]
    assert not engine.readability(" ".join(["word"] * 30) + ".")["plain"]
    assert engine.readability("We will do it. It takes five days.")["plain"]


def test_every_executive_brief_is_plain():
    assert all(a["exec_readability"]["plain"] for a in engine.all_requests())


def test_scorecard_beats_send_everything_to_core():
    rep = evaluate.report()
    assert rep["gate"] and rep["router"] == rep["n"] and rep["all_to_core"] < rep["n"] // 2
