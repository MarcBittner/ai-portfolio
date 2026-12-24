"""Commands that a shell, kubectl or the API server would not carry out as typed must not get a plan."""

import pytest

from fixhold.errors import InputError

INTAKE = "deployment/evidence-intake"


@pytest.mark.parametrize(("fix", "says"), [
    (f"kubectl set resources {INTAKE} --limits=memory=2GB", "'2GB' is not a quantity"),
    (f"kubectl set resources {INTAKE} --requests=memory=2Gi", "request of 2Gi is above the limit of 512Mi"),
    (f"kubectl scale {INTAKE} --replicas=9 --dry-run=client", "--dry-run"),
    (f"kubectl scale {INTAKE} --replicas=9 --current-replicas=7", "--current-replicas"),
    (f"kubectl scale {INTAKE} --replicas=9 && echo done", "one command per line"),
    (f"kubectl scale {INTAKE} --replicas=9 | cat", "one command per line"),
    (f"kubectl scale {INTAKE} deployment/other --replicas=9", "one object"),
    (f"kubectl set resources {INTAKE} deployment/other --limits=memory=2Gi", "one object"),
    (f"kubectl rollout restart {INTAKE} deployment/other", "one object"),
])
def test_a_command_that_would_do_something_else_is_refused(ask, fix, says):
    with pytest.raises(InputError, match=says):
        ask("intake-oom", fix=fix)


def test_a_config_value_must_be_text(ask):
    with pytest.raises(InputError, match="DB_POOL_MAX must be text"):
        ask("case-api-freeze", fix="""kubectl patch cm case-api --type merge -p '{"data":{"DB_POOL_MAX":40}}'""")


def test_an_autoscaler_minimum_above_its_maximum_is_refused(ask):
    with pytest.raises(InputError, match="minReplicas 14 is above maxReplicas 8"):
        ask("triage-backlog", fix="""kubectl patch hpa triage-worker --type merge -p '{"spec":{"minReplicas":14}}'""")


def test_flags_that_change_nothing_here_are_accepted(ask):
    out = ask("intake-oom", fix=f"kubectl --context prod -n evidence-intake scale {INTAKE} --replicas 9")
    assert out["recommended"] == "hold-app"


def test_an_argocd_flag_that_is_not_replayed_is_refused(run):
    with pytest.raises(InputError, match="--dry-run"):
        run("intake-oom", "argocd app sync evidence-intake --dry-run")


def test_a_deletion_can_be_recorded_in_git(ask):
    out = ask("triage-backlog", fix="kubectl delete hpa triage-worker")
    assert out["by_id"]["as-is"]["undone"]["at"] == 5
    assert out["by_id"]["pause-app"]["verdict"] == "holds" and out["recommended"] == "pause-app"


def test_an_app_is_not_emptied_through_git(ask):
    # Argo CD skips automated sync of an app without objects unless allowEmpty is set.
    out = ask("intake-oom", fix=f"kubectl delete {INTAKE}")
    assert out["recommended"] is None and "empty" in out["reason"]


def test_a_text_that_is_too_long_is_named_by_its_box():
    from test_api import post
    assert post(fix="x" * 30_000).json()["error"] == "The fix: more than 20 kB"
    assert post(git="x" * 90_000).json()["error"] == "Git manifests: more than 80 kB"
