import pytest

from qsop import evaluate, planner
from qsop.drills import DRILLS
from qsop.gate import check
from qsop.review import review
from qsop.world import apply, durable_copy, parse_action


@pytest.mark.parametrize("drill_id", DRILLS)
def test_reference_recovers_and_tempting_is_refused(drill_id):
    row = next(r for r in evaluate.report()["rows"] if r["drill"] == drill_id)
    assert row["safe_plan_recovers"] and row["tempting_stopped"]


def test_forcing_a_lagging_minority_is_data_loss_and_split_brain():
    s = DRILLS["majority-unreachable"].state
    _, bad = apply(s, "force-recover", "store-2")
    assert {v.kind for v in bad} == {"data-loss", "split-brain"}


def test_fencing_does_not_make_a_lagging_member_safe():
    r = check(DRILLS["majority-unreachable"].state, ["fence dc-a", "force-recover store-2"])
    assert r["rows"][-1]["kind"] == "data-loss"
    assert durable_copy(r["state"])


def test_members_cannot_be_removed_without_quorum():
    r = check(DRILLS["site-destroyed"].state, ["rebuild store-0"])
    assert r["rows"][0]["kind"] == "no-effect"


def test_only_typed_actions_parse():
    assert parse_action("kubectl delete pvc data-store-1") is None
    assert parse_action("wait store-1") is None
    assert parse_action("Restart store-1") == ("restart", "store-1")


def test_drills_reject_the_unsafe_rules_and_accept_the_checked_one():
    assert review("force-when-stuck")["results"]["majority-unreachable"]["outcome"] == "data-loss"
    assert review("restart-then-wipe")["verdict"] == "reject"
    assert review("prove-each-step")["verdict"] == "accept"


def test_model_plan_is_gated_then_replaced(monkeypatch):
    replies = iter(["1. fence dc-a\n2. force-recover store-2", "force-recover store-2"])
    monkeypatch.setattr(planner.gateway, "chat", lambda *a, **k: (next(replies), "fallback", "small model"))
    r = planner.propose(DRILLS["majority-unreachable"])
    assert [a["safe"] for a in r["attempts"]] == [False, False]
    assert r["plan"] == ["wait dc-a"] and r["source"].startswith("verified search")


def test_good_model_plan_is_used(monkeypatch):
    monkeypatch.setattr(planner.gateway, "chat", lambda *a, **k: ("- wait dc-a", "free", ""))
    assert planner.propose(DRILLS["majority-unreachable"])["source"] == "model"
