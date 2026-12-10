import pytest

from sitelog import check, evals, llm, reader
from sitelog.data import SITES

CO = "Drywall, 5/8 in | 100 sheets | 10"


def site(key, **kw):
    return check.run(SITES[key]["change_order"], SITES[key]["daily_log"], **kw)


@pytest.fixture(autouse=True)
def no_cached_replies():
    reader._REPLIES.clear()


def test_eval_gate_passes():
    out = evals.run()
    assert out["passed"], [c for c in out["cases"] if not c["ok"]]


@pytest.mark.parametrize("rule", ["OVER_QUANTITY", "DUPLICATE_ENTRY", "NOT_ON_CHANGE_ORDER"])
def test_eval_gate_fails_without_a_rule(rule):
    assert not evals.run((rule,))["passed"]


def test_harbor_money():
    out = site("harbor", use_model=False)
    assert out["decision"] == "hold"
    assert out["unwritten_cents"] == 22 * 1850


def test_fraction_in_item_name_is_not_a_quantity():
    out = check.run(CO, '01/01 Hung 100 sheets of 5/8 drywall on level 2.', use_model=False)
    assert out["findings"] == []


def test_model_can_only_pick_an_offered_line(monkeypatch):
    items = reader.change_order(CO)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("7", "free", "m", ""))
    entry = reader.daily_log("01/01 Put up 5 boards.", items)[0]
    assert entry.kind == "unread"


def test_model_pick_is_labelled_and_quantity_comes_from_text(monkeypatch):
    items = reader.change_order(CO)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("1", "free", "m", ""))
    entry = reader.daily_log("01/01 Put up 5 boards.", items)[0]
    assert (entry.kind, entry.by, entry.qty) == ("work", "model", 5)


def test_model_saying_none_goes_to_a_person(monkeypatch):
    items = reader.change_order(CO)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("none", "free", "m", ""))
    entry = reader.daily_log("01/01 Hauled 5 boards away.", items)[0]
    assert (entry.kind, entry.by) == ("unread", "model")


@pytest.mark.parametrize("bad", ["", "Drywall 100 sheets", "Drywall | lots | 10", "Drywall | 5 parsecs | 10"])
def test_unreadable_change_order_is_an_error(bad):
    with pytest.raises(reader.ParseError):
        reader.change_order(bad)
