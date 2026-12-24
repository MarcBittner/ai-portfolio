"""Who can become whom. Each expected path was traced by hand in the sample files."""
import json

import pytest
from conftest import AGENTS, SAMPLE, read

from cutplan.graph import allowed, build, route
from cutplan.load import BadInput

IAM = json.loads((SAMPLE / "iam.json").read_text())


def reach(world, start, jewel):
    path = route(build(world), {f"wl:{start}"}, {f"jewel:{jewel}"})
    return [e.dst for e in path] if path else None


def edited(change):
    iam = json.loads(json.dumps(IAM))
    change({r["RoleName"]: r for r in iam["RoleDetailList"]})
    return read(iam=json.dumps(iam))


def statements(role):
    return role["RolePolicyList"][0]["PolicyDocument"]["Statement"]


def test_wide_secret_permission_is_one_step_from_the_database(world):
    assert reach(world, "agents/support-agent", "Production database password") == [
        "sa:agents/support-agent", "role:support-agent", "jewel:Production database password"]


def test_secret_that_opens_another_role_is_a_step(world):
    assert reach(world, "agents/support-agent", "Customer data key") == [
        "sa:agents/support-agent", "role:support-agent", "role:deployer", "jewel:Customer data key"]


def test_creating_pods_means_running_as_any_account_of_the_namespace(world):
    assert reach(world, "agents/support-agent", "Customer records") == [
        "sa:agents/support-agent", "sa:agents/agent-ops", "role:agent-ops", "jewel:Customer records"]


def test_code_review_reaches_only_the_signing_key(world):
    assert reach(world, "agents/code-review", "Release signing key") == [
        "sa:agents/code-review", "role:code-review", "role:release-runner", "jewel:Release signing key"]
    assert reach(world, "agents/code-review", "Customer records") is None


def test_pass_role_with_a_function_becomes_the_function_role(world):
    steps = {(e.src, e.dst) for e in build(world)}
    assert ("role:agent-ops", "role:billing-function") in steps
    assert ("role:agent-ops", "role:ci") not in steps  # trusts another service


def test_pass_role_alone_or_the_function_alone_is_no_step():
    for sid in ("PassAnyRole", "ManageFunctions"):
        w = edited(lambda r, sid=sid: statements(r["agent-ops"]).__setitem__(
            slice(None), [s for s in statements(r["agent-ops"]) if s["Sid"] != sid]))
        assert ("role:agent-ops", "role:billing-function") not in {(e.src, e.dst) for e in build(w)}


def test_trust_that_names_a_role_is_enough_in_the_same_account():
    w = edited(lambda r: statements(r["code-review"]).pop())  # no sts:AssumeRole statement left
    assert reach(w, "agents/code-review", "Release signing key")


def test_trust_in_the_whole_account_needs_the_permission_too():
    root = {"AWS": "arn:aws:iam::000000000000:root"}

    def change(r, keep):
        r["release-runner"]["AssumeRolePolicyDocument"]["Statement"][0]["Principal"] = root
        if not keep:
            statements(r["code-review"]).pop()
    assert reach(edited(lambda r: change(r, True)), "agents/code-review", "Release signing key")
    assert not reach(edited(lambda r: change(r, False)), "agents/code-review", "Release signing key")


def test_role_that_can_rewrite_policies_reaches_everything():
    w = edited(lambda r: statements(r["code-review"]).append(
        {"Effect": "Allow", "Action": "iam:Put*", "Resource": "*"}))
    assert reach(w, "agents/code-review", "Customer records")


def test_every_row_of_the_log_is_allowed_by_the_sample(world):
    assert all(allowed(world, u.identity, u.action, u.resource) for u in world.log)
    assert not allowed(world, "role/code-review", "kms:Sign", "arn:aws:kms:eu-west-1:000000000000:key/release-signing")


def test_agents_are_found_by_their_annotation(world):
    assert {w.name for w in world.workloads.values() if w.reads_untrusted} == AGENTS


def test_changing_the_code_of_a_function_is_enough_without_pass_role():
    w = edited(lambda r: statements(r["code-review"]).append(
        {"Effect": "Allow", "Action": "lambda:UpdateFunctionCode", "Resource": "*"}))
    assert reach(w, "agents/code-review", "Production database password")[-2:] == [
        "role:billing-function", "jewel:Production database password"]


def test_binding_to_every_signed_in_account_counts():
    cluster = (SAMPLE / "cluster.yaml").read_text().replace(
        "subjects: [{kind: ServiceAccount, name: support-agent, namespace: agents}]",
        "subjects: [{kind: Group, name: 'system:authenticated'}]")
    assert reach(read(cluster=cluster), "agents/code-review", "Customer records")


def test_permissions_missing_from_the_files_are_refused():
    cluster = (SAMPLE / "cluster.yaml").read_text()
    with pytest.raises(BadInput, match="cluster-admin"):
        read(cluster=cluster.replace("kind: Role, name: sandbox-runner}", "kind: ClusterRole, name: cluster-admin}"))
    with pytest.raises(BadInput, match="role/elsewhere"):
        read(cluster=cluster.replace("role/agent-ops", "role/elsewhere"))


def test_role_given_outside_the_files_is_a_warning():
    w = edited(lambda r: r["ci"]["AssumeRolePolicyDocument"]["Statement"].append(
        {"Effect": "Allow", "Principal": {"Service": "pods.eks.amazonaws.com"}, "Action": "sts:AssumeRole"}))
    assert "may be larger" in w.warnings[0]


def test_account_bound_under_its_user_name_counts():
    cluster = (SAMPLE / "cluster.yaml").read_text().replace(
        "subjects: [{kind: ServiceAccount, name: support-agent, namespace: agents}]",
        "subjects: [{kind: User, name: 'system:serviceaccount:agents:code-review'}]")
    assert reach(read(cluster=cluster), "agents/code-review", "Customer records")


@pytest.mark.parametrize("principal", ["*", {"AWS": "*"}, {"AWS": ["arn:aws:iam::000000000000:role/ci", "*"]}])
def test_trust_in_everybody_is_refused(principal):
    with pytest.raises(BadInput, match="deployer.*trusts everybody"):
        edited(lambda r: r["deployer"]["AssumeRolePolicyDocument"]["Statement"][0].update(Principal=principal))
