import json

import pytest
from conftest import SHARED

from fixreach.engine import GateBlocked, evaluate, promote, run_plan, shortcut
from fixreach.workspace import WorkspaceError, load


def rows(state):
    return {s["name"]: s for s in evaluate(state)["services"]}


def cells(row):
    return {env: c["state"] for env, c in row["cells"].items()}


def test_each_reason_the_fix_has_not_arrived(files):
    got = rows(load(files))
    assert {n: r["code"] for n, r in got.items()} == {
        "shipped": "promote", "stale": "rebuild", "pinned": "pinned", "cached": "cache",
    }
    assert cells(got["shipped"]) == {"dev": "clean", "customer": "exposed"}
    assert evaluate(load(files))["headline"]["exposed"] == 4


def test_a_plain_rebuild_leaves_the_pinned_and_the_cached_service_exposed(files):
    state, _ = shortcut(load(files))
    got = rows(state)
    assert cells(got["shipped"])["customer"] == "clean"
    assert cells(got["stale"])["customer"] == "clean"
    assert cells(got["pinned"])["customer"] == "exposed"
    assert cells(got["cached"])["customer"] == "exposed"


def test_the_plan_closes_what_the_plain_rebuild_left(files):
    state, _ = shortcut(load(files))
    state, steps = run_plan(state)
    assert evaluate(state)["headline"]["exposed"] == 0
    prs = [s for s in steps if s["kind"] == "pr"]
    assert [s["service"] for s in prs] == ["pinned"]
    assert "+FROM ghcr.io/example/base:1@sha256:b1" in prs[0]["diff"]
    builds = {s["service"]: s["no_cache"] for s in steps if s["kind"] == "build"}
    assert builds == {"cached": True, "pinned": False}


def test_the_plan_promotes_dev_before_customer_with_the_same_digest(files):
    state, steps = run_plan(load(files))
    envs = [s["env"] for s in steps if s["kind"] == "promote" and s["service"] == "stale"]
    assert envs == ["dev", "customer"]
    row = rows(state)["stale"]
    assert row["cells"]["dev"]["digest"] == row["cells"]["customer"]["digest"]


def test_a_tag_without_a_digest_proves_nothing(files):
    files["envs/customer/values.yaml"] = files["envs/customer/values.yaml"].replace("      digest: sha256:s0\n", "")
    state = load(files)
    assert cells(rows(state)["shipped"])["customer"] == "unproven"


def test_own_workflow_means_unsigned_and_the_gate_refuses(files):
    files["repos/stale/.github/workflows/build.yml"] = "jobs:\n  b:\n    runs-on: ubuntu-latest\n"
    state, _ = shortcut(load(files))
    assert rows(state)["stale"]["code"] == "unsigned"
    with pytest.raises(GateBlocked, match="signature"):
        promote(state, "stale", "dev")
    state, steps = run_plan(state)
    assert any(s["kind"] == "pr" and s["service"] == "stale" for s in steps)
    assert cells(rows(state)["stale"]) == {"dev": "clean", "customer": "clean"}


def test_customer_takes_only_what_dev_runs(files):
    state = load(files)
    state = promote(state, "shipped", "customer")
    assert rows(state)["shipped"]["cells"]["customer"]["digest"] == "sha256:s1"
    with pytest.raises(GateBlocked, match="already"):
        promote(state, "shipped", "customer")


def test_a_stale_shared_base_is_rebuilt_first(files):
    registry = json.loads(files["registry.json"])
    registry["images"] = [i for i in registry["images"] if i["digest"] not in ("sha256:b1", "sha256:s1")]
    registry["images"].append({"repository": "upstream", "tag": "1", "digest": "sha256:u1", "built": "2026-12-09",
                               "packages": {"libssl3": "3.0.0-2"}})
    files["registry.json"] = json.dumps(registry)
    files["envs/dev/values.yaml"] = files["envs/dev/values.yaml"].replace("sha256:s1", "sha256:s0")
    state = load(files)
    assert rows(state)["stale"]["code"] == "base"
    state, steps = run_plan(state)
    assert steps[0]["kind"] == "base"
    assert evaluate(state)["headline"]["exposed"] == 0


def test_no_published_fix_cannot_be_closed(files):
    scan = json.loads(files["scan.json"])
    scan["Results"][0]["Vulnerabilities"][0]["FixedVersion"] = ""
    files["scan.json"] = json.dumps(scan)
    state, steps = run_plan(load(files))
    assert rows(state)["shipped"]["code"] == "nofix"
    assert any(s["kind"] == "cannot" for s in steps)


def test_a_changed_workspace_survives_a_round_trip(files):
    state, _ = run_plan(load(files))
    assert evaluate(load(state.files))["headline"]["exposed"] == 0


@pytest.mark.parametrize("path,text", [
    ("scan.json", "{"),
    ("registry.json", '{"images": [{}]}'),
    ("envs/dev/values.yaml", "services: ["),
    ("envs/dev/values.yaml", "services: 3"),
    ("platform.yaml", "- a"),
    ("repos/stale/Dockerfile", "RUN x"),
    ("apt-index.json", "[1]"),
    ("scan.json", "[" * 100_000),
])
def test_broken_input_names_the_file(files, path, text):
    files[path] = text
    with pytest.raises(WorkspaceError) as err:
        load(files)
    assert err.value.path == path


def test_the_workflow_pull_request_keeps_name_and_triggers(files):
    path = "repos/stale/.github/workflows/build.yml"
    files[path] = (
        "name: build\non:\n  push:\n    branches: [main]\njobs:\n  b:\n    runs-on: ubuntu-latest\n"
        "permissions:\n  packages: write\n"
    )
    state, _ = run_plan(load(files))
    assert state.files[path] == (
        f"name: build\non:\n  push:\n    branches: [main]\njobs:\n  build:\n    uses: {SHARED}\n"
        "    secrets: inherit\npermissions:\n  packages: write\n"
    )


@pytest.mark.parametrize("path,old,new", [
    ("registry.json", '"built": "2026-12-01"', '"built": "last tuesday"'),
    ("platform.yaml", "[dev, customer]", "[dev, dev]"),
])
def test_values_that_would_scramble_the_order_are_refused(files, path, old, new):
    files[path] = files[path].replace(old, new, 1)
    with pytest.raises(WorkspaceError) as err:
        load(files)
    assert err.value.path == path


def test_more_services_than_the_screen_can_hold_are_refused(files):
    files["envs/dev/values.yaml"] += "".join(f"  s{i}:\n    image: {{}}\n" for i in range(120))
    with pytest.raises(WorkspaceError, match="100 services"):
        load(files)
