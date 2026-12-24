"""Which jobs may leave the queue, and what a killed drain leaves behind."""

import json

import pytest

from stuckqueue import drain
from stuckqueue.drain import MemoryBroker, classify, read_message

NOW = 1_000_000.0
TYPICAL = {"image": 4.0, "video": 30.0}
TIMEOUTS = {"sync": 30.0, "webhook": 3600.0}


def msg(key, attempt=1, deadline=None, reply="sync", model="image", published=None):
    headers = {"x-job-key": key, "x-attempt": attempt, "x-model": model, "x-reply": reply}
    if deadline is not None:
        headers["x-deadline"] = deadline
    return read_message(headers, published, f"{key}:{attempt}")


def reasons(messages, margin=0.0):
    return classify(messages, NOW, TYPICAL, TIMEOUTS, margin)


def test_a_job_whose_caller_left_is_dead():
    assert reasons([msg("a", deadline=NOW - 1), msg("b", deadline=NOW + 20)]) == ["caller_gone", None]


def test_a_job_that_cannot_finish_before_the_caller_leaves_is_dead():
    # 4 s of GPU time: 3.9 s left is too late, exactly 4 s is still in time.
    assert reasons([msg("a", deadline=NOW + 3.9), msg("b", deadline=NOW + 4.0)]) == ["too_late", None]


def test_an_old_webhook_job_is_kept():
    # 20 minutes in the queue would be fatal for a caller on the line, not for a webhook with an hour.
    assert reasons([msg("v", reply="webhook", model="video", published=NOW - 1200)]) == [None]
    assert reasons([msg("s", reply="sync", published=NOW - 1200)]) == ["caller_gone"]


def test_the_front_copy_of_a_live_job_is_kept_and_later_ones_go():
    a = [msg("v", 1, NOW + 900, "webhook", "video"), msg("v", 2, NOW + 1200, "webhook", "video")]
    assert reasons(a) == [None, "copy"]


def test_a_dead_first_attempt_does_not_take_its_live_retry_with_it():
    assert reasons([msg("a", 1, NOW - 5), msg("a", 2, NOW + 25)]) == ["caller_gone", None]


def test_a_repeated_drain_drops_what_would_die_before_the_next_pass():
    # 4 s of GPU time and 10 s to the next pass: 13.9 s left is too little, 14 s is enough.
    queue = [msg("a", deadline=NOW + 13.9), msg("b", deadline=NOW + 14)]
    assert reasons(queue) == [None, None]
    assert reasons(queue, margin=10) == ["too_late", None]


@pytest.mark.parametrize("bad", ["soon", float("nan"), float("inf"), None, {"a": 1}, True])
def test_an_unreadable_deadline_keeps_the_job(bad):
    m = read_message({"x-job-key": "a", "x-deadline": bad}, None, "id")
    assert m.deadline is None
    assert reasons([m]) == [None]


def test_millisecond_deadlines_are_understood():
    assert read_message({"x-deadline": 1_766_545_920_000}, None, "id").deadline == 1_766_545_920.0


def sample_queue():
    out = []
    for i in range(12):
        out.append((f"dead{i}", {"x-job-key": f"dead{i}", "x-deadline": NOW - 10, "x-model": "image"}))
        out.append((f"live{i}", {"x-job-key": f"live{i}", "x-deadline": NOW + 900, "x-model": "video"}))
    return MemoryBroker([(h, None, mid) for mid, h in out])


def test_drain_parks_the_dead_and_keeps_live_jobs_in_order():
    broker = sample_queue()
    report = drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS)
    assert broker.queue_ids() == [f"live{i}" for i in range(12)]
    assert broker.parked_ids() == [f"dead{i}" for i in range(12)]
    assert (report["held"], report["parked"], report["kept"]) == (24, 12, 12)


def test_dry_run_changes_nothing():
    broker = sample_queue()
    before = broker.queue_ids()
    report = drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS, dry_run=True)
    assert report["parked"] == 0 and report["reasons"] == {"caller_gone": 12}
    assert broker.queue_ids() == before and broker.parked_ids() == []


@pytest.mark.parametrize("kill_after", range(1, 13))
def test_killed_at_any_point_nothing_is_lost_and_a_second_run_finishes(kill_after):
    broker = sample_queue()
    everything = set(broker.queue_ids())
    with pytest.raises(drain.Killed):
        drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS, kill_after=kill_after)
    broker.drop_connection()
    assert set(broker.queue_ids()) | set(broker.parked_ids()) == everything
    # The one job that was parked but not yet acknowledged is in both places.
    assert len(set(broker.queue_ids()) & set(broker.parked_ids())) == 1

    drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS)
    assert broker.queue_ids() == [f"live{i}" for i in range(12)]
    assert set(broker.parked_ids()) == {f"dead{i}" for i in range(12)}
    assert len(broker.parked_ids()) == 13


def test_undo_puts_each_parked_job_back_once():
    broker = sample_queue()
    with pytest.raises(drain.Killed):
        drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS, kill_after=3)
    broker.drop_connection()
    drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS)
    report = drain.undo(broker)
    assert (report["restored"], report["copies_dropped"]) == (12, 1)
    assert sorted(broker.queue_ids()) == sorted([f"live{i}" for i in range(12)] + [f"dead{i}" for i in range(12)])
    assert broker.parked_ids() == []


def test_a_live_job_near_the_delivery_limit_is_sent_again_with_a_clean_count():
    # Limit 20: after 14 returns the 15th is still a return, after 15 the job is sent again.
    def job(key, returns):
        return {"x-job-key": key, "x-deadline": NOW + 900, "x-model": "video", "x-delivery-count": returns}

    broker = MemoryBroker([(job("a", 15), None, "a"), (job("b", 14), None, "b"), (job("c", 15), None, "c")])
    report = drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS)
    assert (report["kept"], report["sent_again"], report["parked"]) == (3, 2, 0)
    assert broker.queue_ids() == ["b", "a", "c"]
    assert [h.get("x-delivery-count") for h, _, _ in broker.queue] == [14, None, None]

    broker = MemoryBroker([(job("a", 15), None, "a")])
    assert drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS, delivery_limit=0)["sent_again"] == 0
    assert drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS, dry_run=True)["sent_again"] == 1


def test_the_drain_stops_at_the_depth_it_started_with():
    broker = sample_queue()
    report = drain.run(broker, lambda: NOW, TYPICAL, TIMEOUTS, limit=5)
    assert report["held"] == 5
    assert len(broker.queue_ids()) == 24 - 3


def test_the_script_runs_alone_without_the_app(tmp_path):
    import shutil
    import subprocess
    import sys

    script = tmp_path / "drain.py"
    shutil.copy(drain.__file__, script)
    out = subprocess.run([sys.executable, "-I", str(script), "--help"], capture_output=True, text=True)
    assert out.returncode == 0 and "--dry-run" in out.stdout
    assert json.dumps(out.stderr) == '""'
