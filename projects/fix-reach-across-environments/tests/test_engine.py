import json

import pytest
from conftest import SHARED, pods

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
    assert row["cells"]["dev"]["digests"] == row["cells"]["customer"]["digests"]


CUSTOMER = {"shipped": "s0", "stale": "t0", "pinned": "p0", "cached": "c0"}


def test_a_merged_digest_that_was_never_synced_is_still_exposed(files):
    path = "envs/customer/values.yaml"
    files[path] = files[path].replace("sha256:s0", "sha256:s1")
    row = rows(load(files))["shipped"]
    assert cells(row)["customer"] == "exposed"
    assert row["code"] == "unsynced"
    assert row["cells"]["customer"]["git"] == "sha256:s1"

    usual, steps = shortcut(load(files))
    assert cells(rows(usual)["shipped"])["customer"] == "exposed"
    assert [s["env"] for s in steps if s["kind"] == "nochange" and s["service"] == "shipped"] == ["customer"]

    planned, steps = run_plan(load(files))
    assert cells(rows(planned)["shipped"])["customer"] == "clean"
    assert [s["title"][:4] for s in steps if s["service"] == "shipped"] == ["Sync"]


def test_one_old_pod_left_in_a_rollout_keeps_the_service_exposed(files):
    files["envs/customer/pods.json"] = pods(**CUSTOMER | {"shipped": ["s1", "s0"]})
    row = rows(load(files))["shipped"]
    assert row["cells"]["customer"]["digests"] == ["sha256:s1", "sha256:s0"]
    assert cells(row)["customer"] == "exposed"


def test_a_running_digest_without_a_record_proves_nothing(files):
    files["envs/customer/pods.json"] = pods(**CUSTOMER | {"shipped": "ffff"})
    row = rows(load(files))["shipped"]
    assert cells(row)["customer"] == "unproven"
    assert row["code"] == "unproven"


def test_no_running_pod_proves_nothing_and_the_plan_deploys_one(files):
    listed = json.loads(pods(**CUSTOMER))
    listed["items"][0]["status"]["containerStatuses"][0]["imageID"] = ""
    listed["items"][1]["status"]["phase"] = "Succeeded"
    files["envs/customer/pods.json"] = json.dumps(listed)
    got = rows(load(files))
    assert cells(got["shipped"])["customer"] == cells(got["stale"])["customer"] == "unproven"
    planned, _ = run_plan(load(files))
    assert evaluate(load(planned.files))["headline"] | {"today": ""} == {
        "env": "customer", "exposed": 0, "unproven": 0, "total": 4, "oldest_days": None, "today": ""}


@pytest.mark.parametrize("named", ["      digest: sha256:s0\n", ""])
def test_clear_pods_with_another_image_in_git_are_flagged(files, named):
    files["envs/customer/pods.json"] = pods(**CUSTOMER | {"shipped": "s1"})
    path = "envs/customer/values.yaml"
    files[path] = files[path].replace("      digest: sha256:s0\n", named)
    row = rows(load(files))["shipped"]
    assert cells(row)["customer"] == "clean" and row["code"] == "drift"
    planned, _ = run_plan(load(files))
    assert rows(planned)["shipped"]["code"] == "ok"
    assert planned.values["customer"]["services"]["shipped"]["image"]["digest"] == "sha256:s1"


def test_a_pod_nobody_declared_is_counted(files):
    files["envs/customer/values.yaml"] = files["envs/customer/values.yaml"].replace("  shipped:", "  other:")
    state = load(files)
    assert cells(rows(state)["shipped"])["customer"] == "exposed"
    _, steps = run_plan(state)
    assert any(s["kind"] == "refused" and s["service"] == "shipped" for s in steps)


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
    state, title = promote(state, "shipped", "customer")
    assert title.startswith("Promote")
    assert rows(state)["shipped"]["cells"]["customer"]["digests"] == ["sha256:s1"]
    with pytest.raises(GateBlocked, match="already"):
        promote(state, "shipped", "customer")


def test_a_stale_shared_base_is_rebuilt_first(files):
    registry = json.loads(files["registry.json"])
    registry["images"] = [i for i in registry["images"] if i["digest"] not in ("sha256:b1", "sha256:s1")]
    registry["images"].append({"repository": "upstream", "tag": "1", "digest": "sha256:u1", "built": "2026-12-09",
                               "packages": {"libssl3": "3.0.0-2"}})
    files["registry.json"] = json.dumps(registry)
    for path in ("envs/dev/values.yaml", "envs/dev/pods.json"):
        files[path] = files[path].replace("sha256:s1", "sha256:s0")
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
    ("envs/dev/pods.json", "{}"),
    ("envs/dev/pods.json", '{"items": [{"status": {"containerStatuses": [{"imageID": 3}]}}]}'),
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
