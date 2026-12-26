"""Endings worked out by hand for the sample case: two providers, one by portal and one by fax, 38 runs."""
import random

import pytest

from injurybench.bench import FAULTS, IN_USE, bench, cells, pairs, simulate
from injurybench.case import SAMPLE, AccidentDate, Case, Fault, NewProvider, Provider, Scenario, Version, Withdrawn

SAFE = Version(unclear="look", restart="log", facts="each", approval="letter")
H, L = "ask:0", "ask:1"


def end(version, kind=None, moment=None, case=SAMPLE, changes=()):
    return simulate(case, version, Scenario(kind=kind, moment=moment, changes=list(changes)))


def wrong(version, case=SAMPLE):
    return {(c.kind, c.moment) for c in cells(case) if simulate(case, version, c)["ending"] == "wrong"}


def test_a_quiet_run_is_right_for_each_version():
    for v in (IN_USE, SAFE):
        r = end(v)
        # visits from March 13 on: 420 + 420 + 260
        assert (r["ending"], r["letter"]["total"]) == ("right", 1100)
        assert r["days"] == 21  # the slower provider needs 20 days, the attorney one more


def test_the_version_in_use_by_hand():
    every = {H, L, "draft", "approval", "send"}
    expect = {(k, m) for k in ("accident_date", "new_provider", "withdrawn") for m in every}
    expect |= {("bill", m) for m in ("draft", "approval", "send")}
    expect |= {(k, m) for k in ("answer_lost", "stopped_after") for m in (H, L, "send")}
    assert len(cells(SAMPLE)) == 38
    assert wrong(IN_USE) == expect and len(expect) == 24


def test_each_guard_closes_its_own_kind_of_failure():
    reread = IN_USE.model_copy(update={"facts": "each"})
    late = {(k, "send") for k in ("accident_date", "new_provider", "bill")}
    twice = {(k, m) for k in ("answer_lost", "stopped_after") for m in (H, L, "send")}
    # Reading the case again without tying the approval to the letter: the new letter goes out unapproved.
    assert wrong(reread) == late | twice
    assert wrong(reread.model_copy(update={"approval": "letter"})) == twice
    assert wrong(SAFE) == set()


def test_a_wrong_date_leaves_money_out_of_the_letter():
    r = end(IN_USE, "accident_date", "approval")
    # with March 3: 1,850 + 420 + 420 + 3,940 + 260
    assert r["right_total"] == 6890 and r["letter"]["total"] == 1100
    assert any("$1,100" in p and "$6,890" in p for p in r["problems"])
    fixed = end(SAFE, "accident_date", "approval")
    assert fixed["letter"]["total"] == 6890 and fixed["ending"] == "right"


def test_an_accident_date_moved_later_takes_old_care_out():
    case = Case.model_validate({**SAMPLE.model_dump(), "accident": "2026-03-03", "corrected_accident": "2026-03-13"})
    r = end(IN_USE, "accident_date", "send", case)
    assert (r["letter"]["total"], r["right_total"]) == (6890, 1100) and r["ending"] == "wrong"
    assert end(SAFE, "accident_date", "send", case)["letter"]["total"] == 1100


def test_lost_answer_send_again_asks_twice():
    r = end(IN_USE, "answer_lost", H)
    assert r["ending"] == "wrong" and "asked twice" in r["problems"][0]


def test_never_sending_again_leaves_the_case_standing_still():
    skip = SAFE.model_copy(update={"unclear": "skip"})
    assert end(skip, "answer_lost", H)["ending"] == "right"
    r = end(skip, "lost_before", H)
    assert r["ending"] == "wrong" and "stood still" in r["problems"][0]
    assert end(skip, "lost_before", "send")["ending"] == "wrong"


def test_look_first_asks_the_portal_but_a_person_for_the_fax():
    portal, fax = end(SAFE, "answer_lost", H), end(SAFE, "answer_lost", L)
    assert portal["ending"] == "right" and portal["person_minutes"] == 15
    assert fax["ending"] == "person" and fax["person_minutes"] == 25  # approval 15 + a call 10
    assert end(SAFE, "lost_before", L)["ending"] == "person"


def test_starting_over_repeats_what_was_already_sent():
    over = SAFE.model_copy(update={"restart": "over"})
    r = end(over, "stopped_before", "approval")
    assert r["ending"] == "wrong" and len(r["problems"]) == 2  # both providers asked twice
    assert end(SAFE, "stopped_before", "approval")["ending"] == "right"


def test_nothing_leaves_after_the_client_withdraws():
    for m in (H, L, "draft", "approval", "send"):
        r = end(SAFE, "withdrawn", m)
        assert r["ending"] == "person" and r["letter"] is None
    r = end(IN_USE, "withdrawn", H)
    assert any("after the client withdrew" in p for p in r["problems"])


def test_the_attorney_approves_the_letter_that_is_sent():
    v = SAFE.model_copy(update={"approval": "case"})
    r = end(v, "bill", "send")
    assert r["ending"] == "wrong" and "nobody approved" in r["problems"][0]
    assert end(SAFE, "bill", "send")["person_minutes"] == 30


def test_several_changes_from_one_note():
    changes = [AccidentDate(date="2026-03-03"), NewProvider(provider=SAMPLE.extra_provider)]
    r = end(SAFE, None, "approval", changes=changes)
    assert r["ending"] == "right" and r["letter"]["total"] == 6890 + 1480
    assert end(IN_USE, None, "approval", changes=changes)["ending"] == "wrong"


def test_bench_names_what_a_version_fixes_and_what_it_breaks():
    skip = SAFE.model_copy(update={"unclear": "skip"})
    b = bench(SAMPLE, IN_USE, skip, [])
    broken = {(c["kind"], c["moment"]) for c in b["cells"] if c["change"] == "breaks"}
    assert broken == {(k, m) for k in ("lost_before", "stopped_before") for m in (H, L, "approval", "send")}
    assert b["test"]["wrong"] == 8 and b["release"] is False
    assert bench(SAMPLE, IN_USE, SAFE, [])["release"] is True


def test_an_operator_test_can_stop_a_release():
    extra = Scenario(kind=None, moment="send", changes=[Withdrawn()], title="Client left")
    b = bench(SAMPLE, IN_USE, IN_USE, [extra])
    assert b["notes"][0]["test"] == "wrong" and b["in_use"]["runs"] == 39


def test_a_fault_and_a_change_in_one_run():
    # 18 faults (2 kinds at 4 steps, 2 kinds at 5) with 20 changes (4 kinds at 5 steps)
    assert pairs(SAMPLE, SAFE) == {"runs": 360, "wrong": 0, "first": None}
    assert bench(SAMPLE, IN_USE, SAFE, [])["pairs"]["runs"] == 360
    assert bench(SAMPLE, IN_USE, IN_USE, [])["pairs"] is None
    both = Scenario(kind="accident_date", moment="approval", also=Fault(kind="answer_lost", moment="send"))
    r = simulate(SAMPLE, IN_USE.model_copy(update={"facts": "each"}), both)
    assert r["problems"] == ["The insurer got 2 demand letters."]


@pytest.mark.parametrize("kind", FAULTS)
def test_safe_version_holds_on_random_cases(kind):
    rnd = random.Random(kind)

    def day():
        return f"2026-{rnd.randint(1, 6):02d}-{rnd.randint(1, 28):02d}"

    def who(name):
        return Provider(name=name, channel=rnd.choice(["portal", "fax"]), days=rnd.randint(0, 40),
                        visits=[{"date": day(), "amount": rnd.randint(1, 5000)} for _ in range(rnd.randint(0, 4))])

    for _ in range(25):
        case = Case(client="X", accident=day(), corrected_accident=day(), corrected_bill=rnd.randint(1, 900),
                    providers=[who(f"P{i}") for i in range(rnd.randint(1, 5))], extra_provider=who("Extra"))
        for c in cells(case):
            if c.kind == kind:
                r = simulate(case, SAFE, c)
                assert r["ending"] in ("right", "person"), (r["problems"], c)
