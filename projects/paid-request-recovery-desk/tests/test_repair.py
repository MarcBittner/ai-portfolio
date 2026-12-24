import copy

import pytest
from world import by_hand, healthy, join, lost, settings

from paidrequests.checks import report
from paidrequests.portal import try_logins
from paidrequests.repair import decide, replay_everything, run_safe


def three_lost():
    return join(*[lost(n, needed_by=f"2026-12-{n + 7:02d} 12:00") for n in (1, 2, 3)])


def refs(tables):
    return sorted(p["external_ref"] for p in tables["projects"] if p["status"] != "cancelled")


def test_normal_run_repairs_all_and_a_second_run_does_nothing():
    out = run_safe(three_lost(), settings(), [], "answers")
    assert not out["stopped"] and refs(out["tables"]) == ["D-1", "D-2", "D-3"]
    assert report(out["tables"], settings())["items"] == []
    again = run_safe(out["tables"], settings(), out["journal"], "answers")
    assert again["tables"] == out["tables"] and again["journal"] == out["journal"]


@pytest.mark.parametrize("system,after_stop,words", [
    ("silent_after_save", ["D-1", "D-2"], "found"),
    ("silent_before_save", ["D-1"], "absent"),
])
def test_a_lost_answer_stops_the_run_and_continuing_makes_exactly_one_project(system, after_stop, words):
    out = run_safe(three_lost(), settings(), [], system)
    assert out["stopped"] and out["journal"][-1]["state"] == "unknown"
    assert refs(out["tables"]) == after_stop
    assert not any(j["request_id"] == "R-2" and j["op"] == "send_confirmation" for j in out["journal"])
    done = run_safe(out["tables"], settings(), out["journal"], "answers")
    assert not done["stopped"] and refs(done["tables"]) == ["D-1", "D-2", "D-3"]
    assert any(j["state"] == words and j["request_id"] == "R-2" for j in done["journal"])
    assert not any(j["state"] == "unknown" for j in done["journal"])
    assert len(done["tables"]["emails"]) == 3 and len(done["tables"]["invoices"]) == 3


def test_the_input_is_not_changed():
    w = three_lost()
    before = copy.deepcopy(w)
    run_safe(w, settings(), [], "answers")
    assert w == before


def test_plain_replay_makes_the_second_project_that_the_plan_avoids():
    w = join(lost(1), lost(2, target_lang="pt-BR"), lost(3, target_lang="zh-Hant"),
             lost(4, target_lang="de", needed_by="2026-12-06 09:00"))
    w["projects"] = [by_hand(9)]
    r = replay_everything(w, settings())
    # R-1 is doubled, R-2 is right, R-3 is refused, R-4 is booked for a date gone by.
    assert r["replay"] == {"right": 1, "second_project": 1, "refused": 1, "date_passed": 1}
    assert r["plan"] == {"right": 2, "second_project": 0, "refused": 0, "date_passed": 0, "held": 2}


def test_moving_the_project_closes_the_door_for_the_other_client():
    w = join(healthy(1), healthy(2))
    w["projects"][0]["account_id"] = "A-2"
    seen = try_logins(w, settings())
    assert [(x["project_id"], x["opened_by"], x["belongs_to"]) for x in seen["leaks"]] == [("P-1", "Clinic Two", "Clinic One")]
    assert (seen["logins"], seen["opened"]) == (2, 2)
    out = run_safe(w, settings(), [], "answers")
    assert try_logins(out["tables"], settings())["leaks"] == []


def test_a_decision_must_be_one_the_break_offers():
    w = lost()
    w["payments"].append(w["payments"][0] | {"payment_id": "PAY-2"})
    out = decide(w, settings(), [], "R-1", {"op": "refund", "deal_id": "D-1", "payment_id": "PAY-2"})
    assert [p["status"] for p in out["tables"]["payments"]] == ["succeeded", "refunded"]
    with pytest.raises(ValueError):
        decide(w, settings(), [], "R-1", {"op": "refund", "deal_id": "D-1", "payment_id": "PAY-1"})
    with pytest.raises(ValueError):
        decide(out["tables"], settings(), [], "R-1", {"op": "refund", "deal_id": "D-1", "payment_id": "PAY-2"})


def test_a_new_date_must_be_in_the_future_and_frees_the_repair():
    w = lost(needed_by="2026-12-06 09:00")
    with pytest.raises(ValueError):
        decide(w, settings(), [], "R-1", {"op": "set_date", "deal_id": "D-1", "date": "2026-12-06 10:00"})
    out = decide(w, settings(), [], "R-1", {"op": "set_date", "deal_id": "D-1", "date": "2026-12-08 10:00"})
    assert report(out["tables"], settings())["items"][0]["breaks"][0]["steps"][0]["op"] == "create_project"


def test_separate_projects_stop_being_candidates():
    w = lost()
    w["projects"] = [by_hand(8), by_hand(9)]
    out = decide(w, settings(), [], "R-1", {"op": "mark_separate", "deal_id": "D-1"})
    assert report(out["tables"], settings())["items"][0]["breaks"][0]["steps"][0]["op"] == "create_project"


def test_new_ids_do_not_collide_with_ids_already_there():
    w = lost()
    w["projects"] = [by_hand(9001, account_id="A-2"), by_hand(9002, account_id="A-2")]
    out = run_safe(w, settings(), [], "answers")
    assert len({p["project_id"] for p in out["tables"]["projects"]}) == 3
