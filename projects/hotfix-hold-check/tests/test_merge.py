import copy
import json
from pathlib import Path

from fixhold.merge import IgnoreRules, apply, changed, clean, merge_key, out_of_sync, quantity, show_path

CASES = json.loads((Path(__file__).parent / "oracle" / "cases.json").read_text())


def deployment(memory="512Mi", env=(), replicas=None, image="reg/app:1"):
    c = {"name": "app", "image": image, "resources": {"limits": {"memory": memory}},
         "env": [{"name": k, "value": v} for k, v in env]}
    spec = {"template": {"spec": {"containers": [c]}}}
    if replicas is not None:
        spec["replicas"] = replicas
    return {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "d"}, "spec": spec}


def test_a_field_git_owns_is_put_back():
    git, live = deployment(), deployment("2Gi")
    assert out_of_sync(git, git, live)
    assert apply(git, git, live) == git


def test_an_extra_env_entry_is_not_drift_and_survives_a_sync():
    git, live = deployment(env=[("A", "1")]), deployment(env=[("A", "1"), ("DEBUG", "1")])
    assert not out_of_sync(git, git, live)
    assert apply(git, git, live) == live


def test_an_entry_removed_from_git_is_removed_from_the_cluster():
    old, git = deployment(env=[("A", "1"), ("B", "2")]), deployment(env=[("A", "1")])
    assert apply(old, git, copy.deepcopy(old)) == git


def test_replicas_missing_from_git_are_left_alone():
    assert not out_of_sync(deployment(), deployment(), deployment(replicas=14))


def test_quantities_compare_by_value_only_inside_resources():
    git = deployment("2048Mi", env=[("LIMIT", "2048Mi")])
    assert not out_of_sync(git, git, deployment("2Gi", env=[("LIMIT", "2048Mi")]))
    assert out_of_sync(git, git, deployment("2Gi", env=[("LIMIT", "2Gi")]))
    assert quantity("500m") == 0.5 and quantity("abc") is None


def test_ignored_field_hides_drift_but_a_sync_still_overwrites_it():
    rules = IgnoreRules({"ignoreDifferences": [
        {"group": "apps", "kind": "Deployment", "jqPathExpressions": [".spec.replicas"]}]})
    git, live = deployment(replicas=3), deployment(replicas=9)
    assert not out_of_sync(git, git, live, rules)
    assert apply(git, git, live)["spec"]["replicas"] == 3
    assert apply(git, rules.keep_live(git, live), live)["spec"]["replicas"] == 9


def test_paths_read_like_the_manifest():
    paths = [show_path(p) for p in changed(deployment(), deployment("2Gi"))]
    assert paths == ["spec.template.spec.containers[app].resources.limits.memory"]


def test_clean_drops_only_what_the_server_writes():
    o = deployment()
    o["metadata"] |= {"uid": "x", "annotations": {"kubectl.kubernetes.io/last-applied-configuration": "{}", "a": "b"}}
    assert clean(o | {"status": {}})["metadata"] == {"name": "d", "annotations": {"a": "b"}}


def _plain(node, field=None):
    if isinstance(node, dict):
        return {k: _plain(v, k) for k, v in node.items() if v not in ({}, [], None)}
    if isinstance(node, list):
        items = [_plain(i) for i in node]
        key = merge_key(field, items, True)
        return sorted(items, key=lambda i: str(i[key])) if key else items
    return node


def test_two_hundred_cases_agree_with_the_argo_cd_and_kubernetes_libraries():
    assert len(CASES) == 200 and 50 < sum(c["outOfSync"] for c in CASES) < 150
    for c in CASES:
        assert out_of_sync(c["original"], c["target"], c["live"]) == c["outOfSync"], c["name"]
        assert _plain(apply(c["original"], c["target"], c["live"])) == _plain(c["applied"]), c["name"]
