"""The cheapest set of changes, proven on the changed files and against the whole log."""
from conftest import AGENTS, SAMPLE, read

from cutplan.change import apply_ops, replay
from cutplan.graph import build, route
from cutplan.plan import Ask, plan


def ask(**change):
    return Ask(**{"stolen": AGENTS, "window": 90, "days": 30, "approvals": 2, **change})


def ops(got):
    return {c["name"]: (c["how"], c["days"]) for c in got["changes"]}


def effects(got):
    return {(r["workload"], r["effect"]) for r in got["replay"]}


def test_whole_log_worked_out_by_hand(world):
    got = plan(world, ask())
    assert ops(got) == {
        "support-agent / ReadSecrets": (["narrow"], 1),
        "agent-ops / BecomeAdmin": (["approve"], 2.5),  # nothing else uses it, so the statement just moves
        "agent-ops / ReadExports": (["split"], 4),
        "agent-ops / PassAnyRole": (["narrow"], 0.5),
        "code-review / StartRelease": (["split"], 3.5),
    }
    assert got["days"] == 11.5
    assert all(j["after"] == [] for j in got["jewels"])
    assert not [e for e in effects(got) if e[1] == "stops"]
    assert ("person:on-call", "approval") in effects(got)


def test_thirty_days_look_cheaper_and_stop_the_quarter_job(world):
    got = plan(world, ask(window=30))
    assert got["days"] == 8.5
    assert ops(got)["agent-ops / ReadExports"] == (["narrow"], 1)
    assert {e for e in effects(got) if e[1] == "stops"} == {("agents/quarter-export", "stops")}
    assert got["stopped"][0]["days_ago"] == 70


def test_short_of_days_the_heaviest_jewels_are_kept(world):
    got = plan(world, ask(days=10))
    open_after = [j["name"] for j in got["jewels"] if j["after"]]
    assert open_after == ["Customer records"]
    assert got["days"] == 7.5
    assert got["all_closed"]["days"] == 11.5


def test_no_approvals_means_the_admin_step_stays(world):
    got = plan(world, ask(approvals=0))
    assert "agent-ops / BecomeAdmin" not in ops(got)
    assert any(j["after"] for j in got["jewels"])
    assert got["all_closed"] is None and got["needs_approvals"] == 0.5  # 4 uses in 90 days is 0.31 a week


def test_only_the_code_agent_needs_one_change(world):
    got = plan(world, ask(stolen={"agents/code-review"}))
    assert ops(got) == {"code-review / StartRelease": (["split"], 3.5)}


def test_job_moved_beside_the_agent_would_still_be_reachable(world):
    """The agent may start pods in its namespace, so a new account there is no protection."""
    got = plan(world, ask())
    new, _ = apply_ops(world, got["_ops"], got["_rows"])
    assert new.workloads["quarter-export/quarter-export"].account == "quarter-export/quarter-export"
    assert route(build(new), {f"wl:{a}" for a in AGENTS}, {f"jewel:{j}" for j in new.jewels}) is None
    for doc in new.cluster:
        if doc["kind"] == "ServiceAccount" and doc["metadata"]["name"] == "quarter-export":
            doc["metadata"]["namespace"] = "agents"
    new.iam["quarter-export"]["AssumeRolePolicyDocument"]["Statement"][0]["Condition"] = {
        "StringEquals": {"oidc.cluster.example:sub": "system:serviceaccount:agents:quarter-export"}}
    again = read(iam=new.iam_text(), cluster=new.cluster_text())
    assert route(build(again), {"wl:agents/support-agent"}, {"jewel:Customer records"})


def test_changed_files_can_be_read_back_and_say_the_same(world):
    got = plan(world, ask())
    new, moved = apply_ops(world, got["_ops"], got["_rows"])
    again = read(iam=new.iam_text(), cluster=new.cluster_text())
    assert route(build(again), {f"wl:{a}" for a in AGENTS}, {f"jewel:{j}" for j in again.jewels}) is None
    assert replay(again, world.log, moved) == replay(new, world.log, moved)


def test_original_files_are_not_touched(world):
    before = world.iam_text() + world.cluster_text()
    plan(world, ask())
    assert world.iam_text() + world.cluster_text() == before


def test_jewel_the_agent_itself_uses_cannot_be_closed_by_permissions():
    log = (SAMPLE / "access.csv").read_text() + (
        "2027-01-08,agents/support-agent,role/support-agent,secretsmanager:GetSecretValue,"
        "arn:aws:secretsmanager:eu-west-1:000000000000:secret:prod/database,3\n")
    got = plan(read(log=log), ask())
    jewel = next(j for j in got["jewels"] if j["name"] == "Production database password")
    assert jewel["after"] and jewel["needed_by_stolen"] == ["agents/support-agent"]
    assert got["all_closed"] is None
    assert [j["name"] for j in got["jewels"] if j["after"]] == ["Production database password"]


def test_nothing_stolen_nothing_to_do(world):
    got = plan(world, ask(stolen=set()))
    assert got["changes"] == [] and all(j["before"] == [] for j in got["jewels"])


def test_each_change_says_what_stays_open_without_it(world):
    got = plan(world, ask())
    # Traced by hand: agent-ops may become the admin, who reads all four. Passing the billing role reads the password.
    assert {c["name"]: c["without"] for c in got["changes"]} == {
        "support-agent / ReadSecrets": ["Customer data key", "Production database password"],
        "agent-ops / BecomeAdmin": [
            "Customer data key", "Release signing key", "Production database password", "Customer records"],
        "agent-ops / ReadExports": ["Customer records"],
        "agent-ops / PassAnyRole": ["Production database password"],
        "code-review / StartRelease": ["Release signing key"],
    }
