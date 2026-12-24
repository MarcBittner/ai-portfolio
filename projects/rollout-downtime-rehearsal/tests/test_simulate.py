"""Rollouts worked out by hand. Traffic is shared evenly, so every number below is arithmetic."""

import pytest

from rehearsal.facts import Facts, Release
from rehearsal.manifests import parse
from rehearsal.simulate import rehearse


def manifest(replicas=4, surge=1, unavailable=0, pod="", container="", spec="", more=""):
    return f"""
apiVersion: apps/v1
kind: Deployment
metadata: {{name: web}}
spec:
  replicas: {replicas}
  {spec}
  strategy: {{rollingUpdate: {{maxSurge: {surge}, maxUnavailable: {unavailable}}}}}
  template:
    spec:
      {pod}
      containers:
        - name: web
          image: web:1
          {container}
{more}
"""


READY = "readinessProbe: {httpGet: {path: /healthz}, periodSeconds: 5}"
SLEEP_5 = "lifecycle: {preStop: {sleep: {seconds: 5}}}"
SAFE = READY + "\n          " + SLEEP_5


def facts(**changes):
    base = {
        "rps_per_pod": 100, "pull_s": 1, "boot_s": 10, "warm_s": 0, "warm_path": "", "propagation_s": 5, "slow_s": 0, "slow_percent": 0, "db_pool": 0
    }
    return Facts(**{**base, **changes})


def run(before, after, rps, release=None, **changes):
    return rehearse(parse(before), parse(after), facts(**changes), rps, release or Release())


def test_old_pods_without_pre_stop_refuse_traffic_until_the_endpoints_catch_up():
    # 4 pods share 100 rps. Each old pod is still routed for 5 s after it stopped listening: 4 x 25 x 5.
    text = manifest(container=READY)
    result = run(text, text, 100)
    assert result.lost == {"shutdown": 500}
    assert result.completed


def test_pre_stop_as_long_as_the_propagation_loses_nothing():
    text = manifest(container=SAFE)
    assert run(text, text, 100).lost == {}


def test_a_pre_stop_added_in_this_change_does_not_help_the_pods_it_replaces():
    assert run(manifest(container=READY), manifest(container=SAFE), 100).lost == {"shutdown": 500}


def test_without_readiness_probe_traffic_reaches_a_pod_that_is_still_booting():
    # Ready when the container starts at 1, routed from 6, listening from 11: 5 s x 100 rps.
    text = manifest(replicas=1, container=SLEEP_5)
    assert run(text, text, 100).lost == {"booting": 500}


def test_a_cold_pod_drops_what_it_cannot_serve_yet():
    # Listening and ready at 11 with a fifth of its capacity, full after 10 s, 60 rps arriving:
    # capacity 20, 28, 36, 44, 52, 60 leaves 40 + 32 + 24 + 16 + 8.
    text = manifest(replicas=1, container=READY)
    result = run(text, text, 60, warm_s=10, cold_percent=20, propagation_s=0)
    assert result.lost == {"cold": 120}


def test_a_readiness_path_that_waits_for_the_warm_up_removes_the_cold_losses():
    text = manifest(replicas=1, container=READY.replace("/healthz", "/readyz"))
    result = run(text, text, 60, warm_s=10, cold_percent=20, propagation_s=0, warm_path="/readyz")
    assert result.lost == {}


def test_max_unavailable_removes_capacity_that_peak_traffic_needs():
    # 380 rps on 4 pods of 100. One goes first, so 3 pods lose 80 rps until the first new pods serve.
    text = manifest(surge=0, unavailable=1, container=SAFE)
    result = run(text, text, 380)
    assert set(result.lost) == {"short"}
    assert result.lost["short"] % 80 == 0
    assert result.least_capacity == 300
    assert run(text, text, 290).lost == {}


def test_requests_longer_than_the_grace_period_are_cut():
    # 25 rps per pod, 10% take 20 s. Grace 10 minus preStop 5 leaves 5 s: 4 pods x 2.5 x 15 s.
    pod = "terminationGracePeriodSeconds: 10"
    text = manifest(container=SAFE, pod=pod)
    assert run(text, text, 100, slow_s=20, slow_percent=10).lost == {"cut": 150}
    text = manifest(container=SAFE, pod="terminationGracePeriodSeconds: 25")
    assert run(text, text, 100, slow_s=20, slow_percent=10).lost == {}


def test_an_impatient_liveness_probe_restarts_a_slow_boot_forever():
    # Probes at 0, 10 and 20 s after start fail, so the container is killed at 20 s of a 40 s boot.
    liveness = "livenessProbe: {httpGet: {path: /healthz}}"
    text = manifest(container=SAFE + "\n          " + liveness, spec="progressDeadlineSeconds: 120")
    result = run(text, text, 100, release=Release(rollback=False), boot_s=40)
    assert not result.completed
    assert result.restarts["liveness"] >= 2
    assert result.stuck_at == 120
    assert result.lost == {}
    startup = "startupProbe: {httpGet: {path: /healthz}, periodSeconds: 5, failureThreshold: 20}"
    text = manifest(container=f"{SAFE}\n          {liveness}\n          {startup}")
    fixed = run(text, text, 100, boot_s=40)
    assert fixed.completed and fixed.restarts == {}


def test_a_full_surge_asks_for_more_connections_than_the_database_has():
    # 4 pods hold 40 of 55. Four more want 40: one gets in, three are refused at first.
    text = manifest(surge="100%", container=SAFE)
    result = run(text, text, 100, db_pool=10, db_max=55)
    assert result.restarts["database"] >= 3
    assert result.peak_connections_wanted == 80
    text = manifest(surge=1, container=SAFE)
    assert "database" not in run(text, text, 100, db_pool=10, db_max=55).restarts


def test_a_draining_pod_keeps_its_connections_although_max_surge_no_longer_counts_it():
    # At most 5 pods by maxSurge, but the first old one is still finishing a 60 s export.
    pod = "terminationGracePeriodSeconds: 90"
    text = manifest(surge=1, container=SAFE, pod=pod)
    result = run(text, text, 100, db_pool=10, db_max=50, slow_s=60, slow_percent=1)
    assert result.restarts["database"] >= 1


HPA = """---
kind: HorizontalPodAutoscaler
spec:
  scaleTargetRef: {kind: Deployment, name: web}
  minReplicas: 3
  maxReplicas: 12
  metrics: [{type: Resource, resource: {name: cpu, target: {type: Utilization, averageUtilization: 50}}}]
"""


def test_git_replicas_overwrite_the_autoscaler():
    # 400 rps at a target of 50 rps per pod needs 8 pods. Git says 3, so five stop at once.
    text = manifest(replicas=3, container=SAFE, more=HPA)
    result = run(text, text, 400)
    assert result.live_replicas == 8
    assert result.replicas_after_sync == 3
    assert result.least_capacity == 300
    assert result.lost["short"] >= 100 * 5


ERRORS = Release(outcome="errors", error_percent=50, rollback=True, threshold_percent=5, window_s=30, rollback_takes_s=10)


def test_error_rate_rolls_back_after_one_full_window_on_the_new_version():
    text = manifest(container=SAFE, spec="minReadySeconds: 60")
    result = run(text, text, 100, release=ERRORS)
    # New pod ready at 11, routed from 16, so the first full window ends at 46 and the undo lands at 56.
    # It serves a fifth of 100 rps next to 4 old pods, half of it wrong, until 5 s after the undo.
    assert result.rolled_back_at == 56
    assert result.lost == {"errors": pytest.approx(45 * 20 * 0.5)}
    assert result.completed


def test_min_ready_seconds_holds_the_bad_version_to_one_pod():
    fast = manifest(container=SAFE)
    slow = manifest(container=SAFE, spec="minReadySeconds: 60")
    assert run(fast, fast, 100, release=ERRORS).failed > 1.5 * run(slow, slow, 100, release=ERRORS).failed


def test_a_version_that_never_gets_ready_is_undone_at_the_progress_deadline():
    text = manifest(container=SAFE, spec="progressDeadlineSeconds: 90")
    result = run(text, text, 100, release=Release(outcome="never_ready", rollback=True, rollback_takes_s=10))
    assert result.stuck_at == 90
    assert result.rolled_back_at == 100
    assert result.failed == 0


def test_without_automatic_rollback_the_stuck_rollout_just_stays():
    text = manifest(container=SAFE, spec="progressDeadlineSeconds: 90")
    result = run(text, text, 100, release=Release(outcome="never_ready", rollback=False))
    assert result.rolled_back_at is None and not result.completed


def test_recreate_leaves_nobody_to_answer():
    text = manifest(replicas=2, container=SAFE).replace("strategy: {", "strategy: {type: Recreate, ")
    result = run(text, text, 100)
    # Old pods answer during their 5 s preStop and are gone at 6; new ones start at 7, listen at 17,
    # pass the first probe on a 5 s tick (17) and are routed at 22. Seconds 5 to 21 have no endpoint.
    assert result.lost == {"nobody": 1700}


def test_recreate_with_a_bad_version_is_rolled_back_too():
    # Every pod is replaced at once, so the rollout is complete long before the 30 s error window is.
    text = manifest(replicas=2, container=SAFE).replace("strategy: {", "strategy: {type: Recreate, ")
    result = run(text, text, 100, release=ERRORS)
    # Routed at 22, the window is full at 52, the undo lands 10 s later.
    assert result.rolled_back_at == 62


def test_errors_below_the_alert_are_never_undone():
    text = manifest(container=SAFE)
    release = ERRORS.model_copy(update={"error_percent": 4})
    result = run(text, text, 100, release=release)
    assert result.rolled_back_at is None and result.completed
    assert result.failing_at_end == 4


def test_a_rollout_that_outlasts_the_hour_is_not_called_stuck():
    # 60 pods, one at a time, each 71 s: more than an hour, but it moves all the time.
    text = manifest(replicas=60, container=SAFE)
    result = run(text, text, 100, boot_s=60)
    assert not result.completed and result.stuck_at is None
