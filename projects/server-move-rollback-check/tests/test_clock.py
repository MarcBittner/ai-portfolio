"""The way back, worked out on paper first. Times are minutes after the window opens."""

from movecheck.clock import Step, run


def step(name, minutes, undo=0, ttl=None, decision=False, planned=None):
    return Step(name=name, planned=planned or minutes, rehearsed=minutes, undo_planned=undo,
                undo_rehearsed=undo, dns_ttl_seconds=ttl, decision=decision)


def sample(ttl):
    return [step("page", 5, 5), step("backup", 25, planned=20), step("copy", 70, planned=40), step("start", 10, 5),
            step("dns", 5, 5, ttl), step("decide", 30, decision=True), step("open", 5, None)]


def test_dns_cache_runs_beside_the_other_undo_steps():
    # decide ends 5+25+70+10+5+30 = 145. DNS back at 150, cached for 60 more: 210.
    # The other undo steps end at 160, well before.
    clock = run(sample(3600), 180)
    assert (clock.decision.end, clock.decision.back_at, clock.spare) == (145, 210, -30)
    assert [s.back_at for s in clock.steps] == [10, 35, 105, 120, 180, 210, None]


def test_a_short_ttl_leaves_the_undo_steps_in_charge():
    clock = run(sample(300), 180)
    # DNS 150 + 5 = 155; stop app 155; old pool 160.
    assert (clock.decision.back_at, clock.spare) == (160, 20)


def test_the_plan_on_paper_fits():
    # 5+20+40+10+5+30 = 110, DNS back 115, cached until 175.
    clock = run(sample(3600), 180, rehearsed=False)
    assert (clock.decision.back_at, clock.spare) == (175, 5)


def test_undo_steps_are_listed_backwards_with_their_times():
    undo = run(sample(3600), 180).decision.undo
    assert [(u.name, u.start, u.end) for u in undo] == [
        ("dns", 145, 150), ("dns", 150, 210), ("start", 150, 155), ("page", 155, 160)]
    assert [u.wait for u in undo] == [False, True, False, False]


def test_one_step_without_undo_closes_the_way_back_for_all_later_steps():
    steps = [step("a", 5, 5), step("schema", 10, None), step("decide", 10, decision=True)]
    clock = run(steps, 180)
    assert [s.back_at for s in clock.steps] == [10, None, None]
    assert clock.one_way == "schema"
    assert clock.spare is None


def test_an_unrehearsed_step_uses_the_plan_and_is_named():
    steps = [Step(name="a", planned=7, undo_planned=3), step("decide", 10, decision=True)]
    clock = run(steps, 60)
    assert clock.decision.back_at == 20
    assert clock.guesses == ["a", "a (undo)"]
