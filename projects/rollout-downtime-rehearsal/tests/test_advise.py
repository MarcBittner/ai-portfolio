import pytest

from rehearsal.advise import Case, acceptable, findings, fix, verdict, windows
from rehearsal.facts import Facts, Release
from rehearsal.manifests import documents, parse
from rehearsal.samples import samples

SAMPLES = {s["id"]: s for s in samples()}
EIGHT = 8


def case(name, proposed=None, release=None, **changes):
    sample = SAMPLES[name]
    facts = Facts(**{**sample["facts"], **changes})
    return Case(sample["live"], proposed or sample["proposed"], facts, release or Release())


def rush(c):
    return c.facts.traffic[EIGHT]


def fixed(c):
    return Case(c.before_text, fix(c.before_text, c.after_text, c.facts, c.release, rush(c)), c.facts, c.release)


@pytest.mark.parametrize(
    ("name", "status", "first"),
    [
        ("load-board-api", "wait", "replicas"),
        ("carrier-offers", "hold", "startup"),
        ("payment-webhooks", "hold", "database"),
        ("title-documents", "wait", "grace"),
        ("tracking-events", "ship", None),
    ],
)
def test_each_change_gets_the_decision_its_cause_deserves(name, status, first):
    c = case(name)
    assert verdict(c, EIGHT)["status"] == status
    assert next((f.id for f in findings(c, rush(c))), None) == first


@pytest.mark.parametrize("name", SAMPLES)
def test_with_every_fix_the_following_deploy_loses_nothing_at_the_busiest_hour(name):
    c = fixed(case(name))
    later = c.next_deploy()
    assert later.at(rush(c)).failed == 0
    assert verdict(later, EIGHT)["status"] == "ship"
    assert [f.id for f in findings(c, rush(c)) if f.edits] == []


def test_the_first_fixed_deploy_still_loses_what_the_old_pods_drop():
    c = fixed(case("load-board-api"))
    result = c.at(rush(c))
    assert list(result.lost) == ["shutdown"]
    assert [f.id for f in findings(c, rush(c))] == ["old-shutdown"]
    decision = verdict(c, EIGHT)
    assert decision["status"] == "wait" and "Central" in decision["reason"]


def test_the_replicas_finding_goes_away_when_git_and_autoscaler_agree_to_differ():
    c = case("load-board-api")
    text = fix(c.before_text, c.after_text, c.facts, c.release, rush(c), only="replicas")
    assert parse(text).keeps_live_replicas
    assert "# from the first release, before the autoscaler" in text
    assert "replicas" not in [f.id for f in findings(Case(c.before_text, text, c.facts, c.release), rush(c))]


def test_deleting_replicas_without_an_autoscaler_is_caught():
    c = case("tracking-events", SAMPLES["tracking-events"]["proposed"].replace("  replicas: 5\n", ""))
    assert c.at(rush(c)).replicas_after_sync == 1
    assert findings(c, rush(c))[0].id == "replicas"
    assert fixed(c).after.replicas == 5


def test_ignore_differences_alone_is_not_enough():
    c = case("load-board-api")
    text = fix(c.before_text, c.after_text, c.facts, c.release, rush(c), only="replicas")
    half = text.replace("- RespectIgnoreDifferences=true", "- PruneLast=true")
    assert half != text and not parse(half).keeps_live_replicas


def test_more_connections_change_the_advice():
    assert verdict(case("payment-webhooks"), EIGHT)["status"] == "hold"
    assert verdict(case("payment-webhooks", db_max=300), EIGHT)["status"] == "ship"


def test_when_no_surge_fits_the_tool_says_so_instead_of_offering_a_fix():
    c = case("payment-webhooks", db_max=165)
    finding = next(f for f in findings(c, rush(c)) if f.id == "database")
    assert finding.fix is None and "lower the pool size" in finding.evidence


def test_an_app_that_exits_on_sigterm_needs_the_whole_request_in_pre_stop():
    c = case("title-documents", on_sigterm="exit", slow_s=20)
    bundle = fixed(c).after
    assert bundle.pre_stop >= 25 and bundle.grace > bundle.pre_stop
    assert fixed(c).next_deploy().at(rush(c)).failed == 0


def test_the_guard_limits_what_a_bad_version_can_reach():
    release = Release(outcome="errors")
    c = case("tracking-events", release=release)
    held = fixed(c)
    assert held.at(rush(c)).failed < c.at(rush(c)).failed / 3
    assert held.after.deadline > held.after.min_ready


def test_a_service_that_is_too_small_is_not_blamed_on_the_rollout():
    c = case("tracking-events", rps_per_pod=100)
    first = findings(c, rush(c))[0]
    assert first.id == "capacity" and first.fix is None


def test_a_broken_version_is_only_harmless_if_it_was_taken_back():
    release = Release(outcome="never_ready", rollback=False)
    c = case("tracking-events", release=release)
    assert not acceptable(c.at(rush(c)), c.facts, release)


def test_quiet_hours_join_across_midnight():
    good = [hour < 4 or hour >= 22 for hour in range(24)]
    assert windows(good) == [(22, 4)]
    assert windows([True] * 24) == [(0, 24)]
    assert windows([False] * 24) == []


def own(container, rps=100, release=None, **changes):
    text = (
        "kind: Deployment\nmetadata: {name: a}\nspec:\n  replicas: 3\n  template:\n    spec:\n      containers:\n"
        f"        - name: a\n{container}"
    )
    facts = {"rps_per_pod": 100, "boot_s": 40, "traffic": [rps] * 24, **changes}
    return Case(text, text, Facts(**facts), release or Release())


def container_of(text):
    return documents(text)[0]["spec"]["template"]["spec"]["containers"][0]


def test_the_startup_probe_asks_what_the_liveness_probe_asks():
    probe = "          livenessProbe:\n            exec: {command: [check]}\n            periodSeconds: 5\n"
    startup = container_of(fixed(own(probe)).after_text)["startupProbe"]
    assert startup["exec"] == {"command": ["check"]} and "httpGet" not in startup


def test_a_new_readiness_probe_asks_what_the_liveness_probe_asks():
    probe = "          livenessProbe:\n            tcpSocket: {port: 9000}\n            failureThreshold: 9\n"
    assert container_of(fixed(own(probe)).after_text)["readinessProbe"]["tcpSocket"] == {"port": 9000}


def test_an_invented_health_path_is_called_that():
    c = own("          image: a\n")
    readiness = next(f for f in findings(c, 100) if f.id == "readiness")
    assert "/healthz" in readiness.fix and "check that the app has it" in readiness.fix


def test_replacing_a_pre_stop_command_is_said():
    hook = '          lifecycle: {preStop: {exec: {command: ["nginx", "-s", "quit"]}}}\n'
    shutdown = next(f for f in findings(own(hook), 100) if f.id == "shutdown")
    assert "replaces" in shutdown.fix
    assert "replaces" not in next(f for f in findings(own("          image: a\n"), 100) if f.id == "shutdown").fix


def test_a_bad_version_nobody_undoes_is_not_reported_as_cheaper():
    release = Release(outcome="errors", rollback=False)
    c = case("tracking-events", release=release)
    decision = verdict(c, EIGHT)
    # 900 requests/s, 30% wrong.
    assert "270 a second keep failing" in decision["reason"]
    assert decision["title"] == "A bad version keeps failing requests"


def test_a_slow_rollout_is_not_said_to_never_finish():
    text = "kind: Deployment\nmetadata: {name: a}\nspec: {replicas: 60, strategy: {rollingUpdate: {maxSurge: 1, "
    text += "maxUnavailable: 0}}, template: {spec: {containers: [{name: a, readinessProbe: {tcpSocket: {port: 1}}}]}}}\n"
    c = Case(text, text, Facts(rps_per_pod=100, boot_s=60), Release())
    reason = verdict(c, EIGHT)["reason"]
    assert "not finished after an hour" in reason and "never" not in reason
