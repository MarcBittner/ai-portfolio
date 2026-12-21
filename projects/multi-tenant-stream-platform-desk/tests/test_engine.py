from mtspd import engine
from mtspd.sim import stream


def by(policy, crash_at=336):
    return engine.run(policy, crash_at)


def test_checkpointed_recovery_matches_no_crash_run():
    r = by("checkpointed")
    assert r["exact"] and r["correct"] == r["expected"]
    assert r["recovery_replay_events"] == 337 - 300


def test_restart_at_latest_loses_open_window_state():
    r = by("restart-at-latest")
    assert r["wrong"] + r["missing"] > 0 and r["duplicates"] == 0


def test_replay_from_start_duplicates_already_emitted_windows():
    r = by("replay-from-start")
    assert r["duplicates"] > 0 and r["wrong"] == 0 and r["missing"] == 0
    assert r["recovery_replay_events"] == 337


def test_sink_is_truncated_to_the_snapshot_not_the_crash_point():
    for at in (150, 299, 300, 450):
        assert by("checkpointed", at)["duplicates"] == 0


def test_straggler_beyond_watermark_is_counted_not_added():
    evs = [{"key": "a", "t": 1.0, "v": 5, "offset": 0}, {"key": "a", "t": 100.0, "v": 1, "offset": 1}, {"key": "a", "t": 2.0, "v": 9, "offset": 2}]
    j = engine.Job()
    for e in evs:
        j.feed(e)
    j.finish()
    assert j.late == 1 and [(r["win"], r["n"], r["sum"]) for r in j.out] == [(0, 1, 5), (60, 1, 1)]


def test_stream_is_deterministic_and_out_of_order():
    a, b = stream(), stream()
    assert a == b and any(x["t"] > y["t"] for x, y in zip(a, a[1:], strict=False))
