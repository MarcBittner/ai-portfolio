import pytest

from oncall import rules
from oncall.cluster import Snapshot, ev, pod, render, render_sections
from oncall.scenarios import TICKETS, fresh_spec

EXPECT = {"T-1041": "probe-port-mismatch", "T-1042": "missing-env", "T-1043": "oom-killed", "T-1044": "image-not-found",
          "T-1045": "pending-cpu-ceiling", "T-1046": "helm-pending", "T-1047": "irsa-trust-mismatch"}


@pytest.mark.parametrize("tid", EXPECT)
def test_each_ticket_diagnosed_from_evidence_with_cited_lines(tid):
    snap = render(fresh_spec(tid))
    out = rules.triage(snap)
    matched = [f for f in out["findings"] if f["matched"]]
    assert [f["id"] for f in matched] == [EXPECT[tid]]
    assert matched[0]["confidence"] == "high"
    for ref in matched[0]["refs"]:
        sec = next(s for s in snap.sections if s["id"] == ref["section"])
        assert ref["text"] in sec["lines"][ref["line"]]


@pytest.mark.parametrize("tid", EXPECT)
def test_ruled_out_causes_carry_a_reason(tid):
    out = rules.triage(render(fresh_spec(tid)))
    ruled = [f for f in out["findings"] if not f["matched"]]
    assert len(ruled) == len(rules.RULES) - 1
    assert all(f["ruled_out"] for f in ruled)


@pytest.mark.parametrize("tid", EXPECT)
def test_healthy_cluster_matches_nothing(tid):
    spec = fresh_spec(tid)
    fix = next(a for t in TICKETS if t["id"] == tid for a in t["actions"] if a["kind"] == "fix")
    from oncall.scenarios import apply_patch
    apply_patch(spec, fix["patch"])
    snap = render(spec)
    assert snap.health["ok"]
    assert rules.triage(snap)["top"] is None


def _snap(pods, events, logs=None):
    s = Snapshot("ns", "app", "app", pods, events, logs or {}, [])
    s.sections = render_sections({"image": "x", "tag": "t"}, s)
    return s


def test_registry_auth_failure_is_not_a_missing_tag():
    p = pod("app", "a", "0/1", "ImagePullBackOff", 0, "5m", "n1")
    e = ev("5m", "Warning", "Failed", "pod/app-a", 'Failed to pull image "r/app:v1": no basic auth credentials')
    out = rules.triage(_snap([p], [e]))
    assert out["top"] == "image-auth"
    notfound = next(f for f in out["findings"] if f["id"] == "image-not-found")
    assert not notfound["matched"]


def test_probe_timeout_is_slow_start_not_wrong_port():
    p = pod("app", "a", "0/1", "Running", 0, "1m", "n1")
    e = ev("5s", "Warning", "Unhealthy", "pod/app-a", 'Readiness probe failed: Get "http://10.0.0.1:8080/healthz": context deadline exceeded')
    assert rules.triage(_snap([p], [e]))["top"] == "probe-slow-start"


def test_generic_crash_only_when_nothing_more_specific():
    p = pod("app", "a", "0/1", "CrashLoopBackOff", 4, "9m", "n1", "Error", 1)
    assert rules.triage(_snap([p], [], {"app-a": ["boom"]}))["top"] == "app-error"
    p2 = pod("app", "a", "0/1", "CrashLoopBackOff", 4, "9m", "n1", "Error", 1)
    out = rules.triage(_snap([p2], [], {"app-a": ["KeyError: 'DB_URL'"]}))
    assert out["top"] == "missing-env"
    assert not next(f for f in out["findings"] if f["id"] == "app-error")["matched"]


def test_oom_exit_137_without_event_still_matches():
    p = pod("app", "a", "1/1", "Running", 3, "1d", "n1", None, 137)
    assert rules.triage(_snap([p], []))["top"] == "oom-killed"
