import random
import re

import pytest

from cases import SECOND, desk, prod, random_desk, tr
from transportdesk.advice import apply_move, review
from transportdesk.engine import AFTER, FIRST, SECOND_W
from transportdesk.sample import sample
from transportdesk.table import BadTable, from_text, to_text


def row(r, end):
    return next(t for t in r["transports"] if t["id"].endswith(end))


def test_the_reason_names_the_change_that_travels_along():
    r = review(sample())
    t = row(r, "409")
    assert t["window"] == AFTER
    assert "FDVK900401" in t["why"] and "ZFI_CLAIM_POST" in t["why"]


def test_the_reason_names_the_fix_that_would_be_undone():
    assert "FDVK900415" in row(review(sample()), "411")["why"]


def test_a_plan_that_waits_for_a_test_says_so():
    r = review(sample())
    assert row(r, "416")["needs"] == ["tested"]
    # 420 is tested itself, but uses the class of 416.
    assert row(r, "420")["window"] == SECOND_W
    assert row(r, "420")["needs"] == ["tested"]
    assert "Only if the test of FDVK900416 passes by Tue 29 Sep" in row(r, "420")["why"]


def test_a_planned_approval_is_not_reported_as_given():
    d = apply_move(desk(tr("A", 10, "X", approver="Dev"), tr("B", 12, "Y", uses=["X"])), "approval", "A")
    r = review(d)
    assert row(r, "A")["window"] == FIRST
    assert row(r, "A")["needs"] == ["approved"]
    assert "Only once someone other than Dev approves it." in row(r, "A")["why"]
    assert "Tested, approved" not in row(r, "A")["why"]
    # B is approved itself, but uses the object of A.
    assert row(r, "B")["needs"] == ["approved"]
    assert "Only once someone other than Dev approves it." in r["memo"]


def test_a_planned_new_release_is_not_reported_as_done():
    r = review(apply_move(sample(), "clean", "FDVK900409"))
    assert row(r, "409")["needs"] == ["released again"]
    assert "retested and approved" in row(r, "409")["why"]
    assert "retested and approved" in r["memo"]
    # What is built on a new release waits for it too.
    r = review(desk(tr("A", 10, "X", clean=True), tr("B", 12, "Y", uses=["X"])))
    assert row(r, "B")["needs"] == ["released again"]
    assert "Only once the new release of A is ready." in row(r, "B")["why"]


def test_out_of_hours_is_a_reason_of_its_own():
    d = desk(tr("A", 10, "X", watch_hours=8, miss_cost=5000), tr("B", 11, "Y", watch_hours=8, miss_cost=100), analyst=10)
    why = row(review(d), "B")["why"]
    assert "8 h" in why and "2 h" in why and "Analyst" in why


def test_the_first_plan_of_the_sample_by_hand():
    # Waiting: 401 9,000; 409 40,000 + 10 x 2,400; 411 22,000; 413 2,400; 427 800. Second night: nothing with a daily cost.
    r = review(sample())
    assert r["cost"] == 9_000 + 64_000 + 22_000 + 2_400 + 800 == 98_200


def test_the_best_move_is_tried_not_guessed():
    r = review(sample())
    best = r["moves"][0]
    d = apply_move(sample(), best["kind"], best["id"], best["relief"])
    assert review(d)["cost"] == r["cost"] - best["saves"]
    kinds = {(m["kind"], m["id"][-3:]): m for m in r["moves"]}
    clean = kinds["clean", "409"]
    assert clean["saves"] == 64_000 - 2_400
    assert clean["hours"] == 10


def test_one_rebuild_uses_the_hours_the_next_one_needs():
    # Senior developer: 40 - 8 - 20 = 12 h. Rebuilding 409 takes 10, so 411 (8 h) cannot follow.
    d = apply_move(sample(), "clean", "FDVK900409")
    d = apply_move(d, "clean", "FDVK900411")
    r = review(d)
    assert row(r, "409")["window"] == SECOND_W
    assert row(r, "411")["window"] == AFTER
    assert "Senior developer" in row(r, "411")["why"]
    hours = next(m for m in r["moves"] if list(m["relief"]) == ["Senior developer"])
    assert hours["relief"] == {"Senior developer": 6}
    after = review(apply_move(d, "hours", hours["id"], hours["relief"]))
    assert row(after, "411")["window"] == SECOND_W
    # The GL analyst has 14 h: 5 for this one, 6 for the bank format, so the 8 h allocation waits: 22,000 - 12,000.
    assert row(after, "420")["window"] == AFTER
    assert hours["saves"] == 10_000
    assert [x[-3:] for x in hours["out"]] == ["420"]


def test_a_rebuild_nobody_has_hours_for_comes_with_the_hours_it_needs():
    r = review(apply_move(sample(), "clean", "FDVK900409"))
    m = next(m for m in r["moves"] if m["id"].endswith("411"))
    assert (m["kind"], m["relief"], m["saves"]) == ("clean", {"Senior developer": 6}, 10_000)
    assert "take 6 h of incident work off Senior developer" in m["text"]
    assert [x[-3:] for x in m["out"]] == ["420"]


def test_a_change_pushed_out_by_hours_does_not_blame_one_that_goes_in():
    d = apply_move(apply_move(sample(), "clean", "FDVK900409"), "clean", "FDVK900411", {"Senior developer": 6})
    r = review(d)
    assert row(r, "416")["window"] == SECOND_W
    pushed = row(r, "420")
    assert "8 h of GL analyst, who has 3 h left" in pushed["why"]
    assert "waits" not in pushed["why"]
    assert pushed["production"]["window"] == SECOND_W
    assert pushed["production"]["problems"] == []


def test_a_reason_never_calls_a_change_waiting_that_goes_in():
    for seed in range(1200):
        r = review(random_desk(random.Random(seed)))
        window = {t["id"]: t["window"] for t in r["transports"]}
        for t in r["transports"]:
            for id in re.findall(r"(T\d) (?:waits|is not)", t["why"]):
                assert window[id] == AFTER, (seed, t["id"], t["why"])


def test_what_was_built_on_a_replaced_release_must_be_released_again():
    r = review(desk(tr("A", 10, "X", clean=True, miss_cost=900), tr("B", 12, "X", miss_cost=100)))
    assert "A is released again, so B must be too" in row(r, "B")["why"]


def test_relief_reaches_someone_who_is_already_over_committed():
    d = desk(tr("A", 10, "X", watch_hours=5))
    d.team[1].hours, d.team[1].incident_hours = 10, 14
    m = review(d)["moves"][0]
    assert m["relief"] == {"Analyst": 5}
    assert apply_move(d, m["kind"], m["id"], m["relief"]).team[1].free == 5


def test_no_move_is_offered_that_saves_nothing():
    for m in review(sample())["moves"]:
        assert m["saves"] > 0


def test_a_failed_test_gets_no_shortcut():
    assert not [m for m in review(sample())["moves"] if m["id"].endswith("427")]


def test_import_anyway_shows_what_production_would_hold():
    t = row(review(sample()), "409")
    assert [p["kind"] for p in t["production"]["problems"]] == ["carried"]
    post = next(o for o in t["production"]["objects"] if o["object"] == "ZFI_CLAIM_POST")
    assert [c["id"][-3:] for c in post["then"]] == ["312", "401", "409"]
    assert [c["state"] for c in post["then"]] == ["live", "carried", "new"]


def test_the_new_release_leaves_the_unready_change_out_of_production():
    t = row(review(apply_move(sample(), "clean", "FDVK900409")), "409")
    post = next(o for o in t["production"]["objects"] if o["object"] == "ZFI_CLAIM_POST")
    assert t["production"]["problems"] == []
    assert [c["id"][-3:] for c in post["then"]] == ["312", "409"]


def test_what_waits_must_be_released_again_when_a_newer_version_went_in():
    d = apply_move(sample(), "clean", "FDVK900409")
    r = review(d)
    assert row(r, "401")["release_again"] == ["FDVK900409"]
    assert "FDVK900401" in r["memo"] and "release it again" in r["memo"]


def test_the_memo_lists_the_imports_in_order():
    memo = review(sample())["memo"]
    night = memo.split("Mon 28 Sep")[1].split("Tue 29 Sep")[0]
    assert [x for x in ("406", "418", "425", "429") if f"FDVK900{x}" in night] == ["406", "418", "425", "429"]
    assert night.index("406") < night.index("418") < night.index("425") < night.index("429")


# --- the reader's own queue ----------------------------------------------------------------


def test_the_sample_survives_the_round_trip_through_text():
    d = sample()
    assert from_text(d.calendar, **to_text(d)) == d


HEAD = "id;title;released;developer;objects;uses;test;test_due;approver;in_close;miss_cost;day_cost;watcher;watch_hours;rework_hours;clean"
TEAM = "name;hours;close_hours;incident_hours\nDev;40;0;0"


def load(queue, team=TEAM, production=""):
    return from_text(sample().calendar, queue=queue, team=team, production=production)


def test_a_short_table_is_enough():
    d = load("id,title,released,developer,objects,test,approver,watcher\nK1,Fix,2026-09-20 10:00,Dev,ZX ZY,passed,Boss,Dev")
    assert d.queue[0].objects == ["ZX", "ZY"]
    assert review(d)["transports"][0]["window"] == FIRST


@pytest.mark.parametrize("queue,says", [
    ("", "queue is empty"),
    ("id;title\nK1;Fix", "column 'released'"),
    (HEAD + "\nK1;Fix;yesterday;Dev;ZX;;passed;;Boss;;;;Dev;;;", "line 2: released"),
    (HEAD + "\nK1;Fix;2026-09-20 10:00;Dev;ZX;;maybe;;Boss;;;;Dev;;;", "line 2: test"),
    (HEAD + "\nK1;Fix;2026-09-20 10:00;Nobody;ZX;;passed;;Boss;;;;Dev;;;", "'Nobody' is not in the team"),
    (HEAD + "\nK1;Fix;2026-09-20 10:00;Dev;;;passed;;Boss;;;;Dev;;;", "line 2: objects"),
    (HEAD + "\nK1;Fix;2026-09-20 10:00;Dev;ZX;;passed;;Boss;;-5;;Dev;;;", "line 2: miss_cost"),
    ("\n".join([HEAD] + [f"K{i};Fix;2026-09-20 10:00;Dev;ZX;;passed;;Boss;;;;Dev;;;" for i in range(15)]), "at most 14"),
])
def test_a_bad_table_says_where(queue, says):
    with pytest.raises(BadTable) as e:
        load(queue)
    assert says in str(e.value)


def test_an_own_queue_without_production_still_finds_the_trap():
    d = desk(tr("A", 10, "X", test="open", test_due=SECOND), tr("B", 12, "X"), production=[prod("P", 1, "X")])
    r = review(d)
    assert row(r, "B")["window"] == SECOND_W
    assert "A" in row(r, "B")["why"]
