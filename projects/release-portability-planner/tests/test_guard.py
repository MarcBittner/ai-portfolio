"""A proposed patch, from a model, a rule or a person, passes the same checks."""
import pytest

from portability.checks import check
from portability.fixes import recipe
from portability.guard import judge

EXPORT = {"kind": "Deployment", "name": "export-worker"}
POD = "/spec/template/spec"


@pytest.fixture
def shared(release, sites):
    return next(f for f in check(release, sites["National Archive"]) if f.kind == "shared")


@pytest.fixture
def judged(release, sites, shared):
    def run(patches):
        got = judge(release, sites["National Archive"], shared, patches)
        return got["ok"], [c["name"] for c in got["checks"] if not c["ok"]]
    return run


def test_recipes_pass(release, sites):
    for name, kind in (("National Archive", "shared"), ("Kestrel Defence", "egress")):
        f = next(f for f in check(release, sites[name]) if f.kind == kind and f.subject != "TELEMETRY_URL")
        got = judge(release, sites[name], f, recipe(release, sites[name], f))
        assert got["ok"], got


def test_shortcut_that_loses_the_exports_is_refused(judged):
    ok, failed = judged([{"target": EXPORT, "ops": [
        {"op": "replace", "path": f"{POD}/volumes/0", "value": {"name": "exports", "emptyDir": {}}}]}])
    assert not ok and failed == ["Keeps stored data"]


def test_dropping_the_mount_without_the_switch_is_refused(judged):
    ok, failed = judged([{"target": EXPORT, "ops": [
        {"op": "remove", "path": f"{POD}/containers/0/volumeMounts/0"}, {"op": "remove", "path": f"{POD}/volumes/0"}]}])
    assert not ok and failed == ["Keeps stored data"]


GOOD = [
    {"op": "replace", "path": f"{POD}/containers/0/env/0/value", "value": "objects"},
    {"op": "add", "path": f"{POD}/containers/0/env/-",
     "value": {"name": "EXPORT_ENDPOINT", "value": "https://objects.archive.local"}},
    {"op": "remove", "path": f"{POD}/containers/0/volumeMounts"}, {"op": "remove", "path": f"{POD}/volumes"},
]


@pytest.mark.parametrize(("extra", "name"), [
    ({"op": "replace", "path": "/spec/replicas", "value": 0}, "Keeps the workload running"),
    ({"op": "replace", "path": f"{POD}/containers/0/image", "value": "registry.catalog.example/other/tool:1"},
     "Same software"),
    ({"op": "add", "path": f"{POD}/containers/0/command", "value": ["sleep"]}, "Same software"),
    ({"op": "replace", "path": f"{POD}/containers/0/securityContext/runAsNonRoot", "value": False},
     "No weaker security"),
    ({"op": "add", "path": f"{POD}/hostNetwork", "value": True}, "No weaker security"),
])
def test_good_patch_with_something_smuggled_in_is_refused(judged, extra, name):
    assert judged([{"target": EXPORT, "ops": GOOD}]) == (True, [])
    ok, failed = judged([{"target": EXPORT, "ops": [*GOOD, extra]}])
    assert not ok and name in failed


def test_endpoint_outside_the_air_gap_is_a_new_problem(judged):
    ops = [GOOD[0], {**GOOD[1], "value": {"name": "EXPORT_ENDPOINT", "value": "https://s3.amazonaws.com"}}, *GOOD[2:]]
    ok, failed = judged([{"target": EXPORT, "ops": ops}])
    assert not ok and "Causes no new problem" in failed


def test_other_resources_are_out_of_bounds(judged):
    ok, failed = judged([{"target": EXPORT, "ops": GOOD},
                         {"target": {"kind": "Service", "name": "graph-store"}, "delete": True}])
    assert not ok and "Stays with this problem" in failed


@pytest.mark.parametrize("patches", [
    [], "text", [{"target": EXPORT}], [{"target": {"kind": "Deployment", "name": "nobody"}, "ops": GOOD}],
    [{"target": EXPORT, "ops": [{"op": "remove", "path": "/spec/nothing/here"}]}],
    [{"target": EXPORT, "ops": [{"op": "move", "path": "/spec", "from": "/metadata"}]}],
    [{"target": EXPORT, "ops": [{"op": "add", "path": "/spec/template/spec/volumes/x", "value": 1}]}],
    [{"target": EXPORT, "ops": [{"op": "replace", "path": "/spec/template/spec", "value": None}]}],
    [{"target": EXPORT, "ops": [{"op": "replace", "path": "/spec/template/spec/containers", "value": "none"}]}],
])
def test_malformed_patch_is_refused_not_a_crash(judged, patches):
    ok, failed = judged(patches)
    assert not ok and failed
