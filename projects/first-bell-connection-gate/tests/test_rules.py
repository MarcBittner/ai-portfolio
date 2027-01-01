"""Every expected number here was worked out by hand from the sample files before the code existed."""
import pytest

from bellgate import autoscaler, budget, replay
from bellgate.files import read_repo
from bellgate.sample import change_files, main_files


def change(**edits):
    files = change_files()
    for path, (old, new) in edits.values():
        assert old in files[path]
        files[path] = files[path].replace(old, new)
    return files


def hpa(**kw):
    return autoscaler.Hpa(**{"min": 6, "max": 30, "target": 0.6, **kw})


# --- the connection budget ---


def test_main_fits_to_the_last_connection():
    # 14 x 2 x 5 + 10 x 1 x 8 + 3 x 4 + 6 = 238, and 250 - 3 reserved - 9 other = 238
    b = budget.ledger(read_repo(main_files()))
    assert [(r.name, r.connections) for r in b.rows] == [
        ("classroom-api", 80), ("filter-api", 140), ("overnight-risk-digest", 6), ("risk-alerts-worker", 12)]
    assert (b.usable, b.ceiling, b.free) == (238, 238, 0)


def test_the_change_asks_for_160_more_than_there_are():
    b = budget.ledger(read_repo(change_files()))
    assert (b.ceiling, b.free) == (398, -160)
    # ceil(25% of 30) = 8 extra pods of 10 connections while filter-api is deployed
    assert (b.rollout_service, b.rollout_extra) == ("filter-api", 80)


def test_overflow_counts():
    f = change(a=("apps/filter-api/deployment.yaml", ("            - name: WORKERS",
        "            - name: DB_MAX_OVERFLOW\n              value: \"10\"\n            - name: WORKERS")))
    assert budget.ledger(read_repo(f)).row("filter-api").per_pod == 30  # 2 x (5 + 10)


def test_default_limit_comes_from_the_memory_of_the_tier():
    f = change(a=("infra/database.tf", ('name  = "max_connections"', 'name  = "log_connections"')))
    db = read_repo(f).db
    assert (db.max_connections, db.explicit) == (400, False)  # 7.5 GB


# --- the autoscaler, after the Kubernetes algorithm ---


def test_hpa_basic_ratio():
    # 10 pods at 90% against a 60% target: ceil(10 x 1.5) = 15
    assert autoscaler.desired(hpa(), 10, ready=10, ready_usage=9.0) == 15


def test_hpa_tolerance():
    assert autoscaler.desired(hpa(), 10, ready=10, ready_usage=6.5) == 10  # 1.083 is inside 0.1


def test_hpa_counts_pods_that_are_not_ready_as_idle():
    # 20 ready at 100% and 10 that cannot connect: 20/30/0.6 = 1.11, ceil(33.3) = 34. At 19: 1.06, no change.
    assert autoscaler.desired(hpa(), 30, ready=20, ready_usage=20.0) == 34
    assert autoscaler.desired(hpa(), 30, ready=19, ready_usage=19.0) == 30


def test_hpa_step_up_is_limited_and_step_down_waits_five_minutes():
    s = autoscaler.Scaler(hpa(max=100))
    assert s.step(0, 6, 40) == 12  # the larger of +100% and +4 pods in 15 s
    s = autoscaler.Scaler(hpa(max=100))
    assert s.step(0, 2 + 4, 20) == 12
    s = autoscaler.Scaler(hpa())
    assert s.step(0, 20, 20) == 20
    assert s.step(15, 20, 8) == 20
    assert s.step(300, 20, 8) == 20
    assert s.step(330, 20, 8) == 8


def test_lowering_the_maximum_acts_at_once():
    assert autoscaler.Scaler(hpa(max=11)).step(0, 30, 30) == 11


def test_own_scale_up_policy():
    h = hpa(max=100, up=[("Pods", 2, 60)])
    s = autoscaler.Scaler(h)
    assert s.step(0, 6, 40) == 8
    assert s.step(15, 8, 40) == 8
    assert s.step(60, 8, 40) == 10


# --- last Monday again ---


def test_main_runs_out_of_processor_not_of_connections():
    r = replay.run(read_repo(main_files()))
    assert r.first_refused is None
    s = r.services["filter-api"]
    # 14 pods x 0.5 core / 4 ms = 1,750 of 2,600
    assert (max(s.pods), s.worst.offered, s.worst.served) == (14, 2600, 1750)
    assert r.services["classroom-api"].worst is None
    assert r.jobs["overnight-risk-digest"].started == "08:50"


def test_the_change_hurts_the_neighbours():
    r = replay.run(read_repo(change_files()))
    assert "08:38" <= r.first_refused <= "08:46"
    # 238 - 12 for the worker - 32 for four classroom pods = 194 left for filter-api
    assert r.at("08:50").used == {"filter-api": 194, "classroom-api": 32, "risk-alerts-worker": 12}
    c = r.services["classroom-api"]
    assert (c.worst.offered, c.worst.served) == (700, 400)  # 4 pods x 100
    job = r.jobs["overnight-risk-digest"]
    assert (job.started, job.failed) == (None, "09:05")


def test_never_more_connections_than_usable():
    r = replay.run(read_repo(change_files()))
    assert max(sum(t.used.values()) for t in r.ticks) == 238


# --- rollouts ---


@pytest.mark.parametrize("text,count,up,expected", [("25%", 30, True, 8), ("25%", 30, False, 7), (3, 30, True, 3), (0, 9, False, 0)])
def test_surge_rounds_up_and_unavailable_rounds_down(text, count, up, expected):
    assert replay.share(text, count, up) == expected
