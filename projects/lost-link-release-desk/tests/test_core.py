from lostlink import access, engine


def by_id(result):
    return {s["id"]: s for s in result["stations"]}


def test_self_revert_saves_a_station_that_cut_itself_off():
    guarded = engine.rollout("cutoff", guard=True, halt=False)
    bare = engine.rollout("cutoff", guard=False, halt=False)
    assert guarded["site_visits"] == 0
    assert by_id(guarded)["north-ridge"]["version"] == "old"
    assert bare["site_visits"] >= 4
    assert by_id(bare)["north-ridge"]["outcome"] == "stranded"


def test_halt_stops_the_bad_release_after_the_first_wave():
    r = engine.rollout("crash", wave=2, halt=True)
    assert [s["outcome"] for s in r["stations"][2:]] == ["halted"] * 4


def test_no_install_during_a_field_operation():
    waits = by_id(engine.rollout("good", halt=False))["cold-spring"]
    assert waits["events"][0] == [waits["events"][0][0], "Waiting: field operation running"]
    assert [e for e in waits["events"] if e[1].startswith("Downloading")][0][0] >= 35


def test_window_shorter_than_a_storm_reverts_a_sound_update():
    short = by_id(engine.rollout("good", window=10, halt=False))
    long = by_id(engine.rollout("good", window=30, halt=False))
    assert short["high-camp"]["outcome"] == "reverted"
    assert long["high-camp"]["outcome"] == "updated"
    assert short["basin-east"]["outcome"] == "credential"


def test_sample_policy_has_the_over_wide_rule_and_removing_it_passes():
    bad = access.check(access.SAMPLE)
    assert bad["failed"] == 1
    fixed = access.check({**access.SAMPLE, "acls": access.SAMPLE["acls"][:-1]})
    assert fixed["failed"] == 0
