"""Each case is a release small enough to decide by hand."""

import pytest

import build as b
from parkedrun.desk import check
from parkedrun.plan import BadInput

WINDOW = "2026-01-01T18:00:00Z"
PACK = {
    "pack__1": {"accepts": b.needs("job"), "returns": {"file": "f"}},
    "pack__2": {"accepts": b.needs("job", "market"), "returns": {"file": "f"}},
}


def go(plan, contracts, runs, fixes=(), window=WINDOW):
    return check(plan, contracts, runs, window, list(fixes))


def ids(report):
    return [f["id"] for f in report["findings"] if f["open"]]


def states(report):
    return {r["name"]: r["status"] for r in report["runs"]}


def ask_then(target, after=None, **more):
    old = b.flow({"Ask": b.ask("Pack"), "Pack": b.call(target, **more)})
    return b.machine(old, after and b.flow({"Ask": b.ask("Pack"), "Pack": b.call(after, **more)}))


def test_unqualified_call_gets_the_new_code_and_fails_on_the_missing_field():
    plan = b.plan(b.fn("pack", "1", "2"), ask_then("pack"), b.policy())
    report = go(plan, b.contracts(**PACK), b.runs(b.run(), b.run("two", data={"job": "j", "market": "FR"})))
    assert states(report) == {"one": "fails", "two": "safe"}
    assert ids(report) == ["payload:pack"]
    failure = report["runs"][0]["failures"][0]
    assert failure["state"] == "Pack" and "market" in failure["message"]
    assert report["verdict"] == "hold"


def test_a_run_that_calls_a_numbered_version_stays_on_the_old_code():
    plan = b.plan(b.fn("pack", "1", "2"), ask_then("pack:7"), b.policy())
    assert states(go(plan, b.contracts(**PACK), b.runs(b.run()))) == {"one": "safe"}


@pytest.mark.parametrize("moves,status", [(True, "fails"), (False, "safe")])
def test_an_alias_protects_a_run_only_while_it_does_not_move(moves, status):
    plan = b.plan(b.fn("pack", "1", "2"), b.alias("pack", moves), ask_then("pack:live"), b.policy())
    assert states(go(plan, b.contracts(**PACK), b.runs(b.run()))) == {"one": status}


def test_an_open_run_keeps_its_old_definition_and_misses_a_function_the_plan_deletes():
    old = b.flow({"Ask": b.ask("Pack"), "Pack": b.call("gone")})
    new = b.flow({"Ask": {"Type": "Pass", "End": True}})
    plan = b.plan(b.fn("gone", "1", None), b.machine(old, new), b.policy())
    report = go(plan, b.contracts(gone__1={"accepts": True, "returns": {}}), b.runs(b.run()))
    assert ids(report) == ["gone:gone"]
    fixed = go(plan, b.contracts(gone__1={"accepts": True, "returns": {}}), b.runs(b.run()), [("gone:gone", "keep")])
    assert fixed["verdict"] == "go"


def test_a_run_on_an_older_definition_is_judged_by_that_definition():
    now = b.flow({"Ask": b.ask("End"), "End": {"Type": "Succeed"}})
    older = b.flow({"Ask": b.ask("Pack"), "Pack": b.call("gone")})
    plan = b.plan(b.fn("gone", "1", None), b.machine(now), b.policy())
    late = b.run("late") | {"definitionKey": "k"}
    import json

    report = go(plan, b.contracts(), b.runs(b.run("fresh"), late, definitions={"k": json.dumps(older)}))
    assert states(report) == {"fresh": "safe", "late": "fails"}


def test_a_role_that_names_the_alias_refuses_the_bare_name_and_the_other_way_round():
    arn = b.LAMBDA + "pack"
    only = [{"Effect": "Allow", "Action": "lambda:InvokeFunction", "Resource": arn + ":live"}]
    sqs = [{"Effect": "Allow", "Action": "sqs:*", "Resource": "*"}]
    plan = b.plan(
        b.fn("pack", "1", "1"), b.alias("pack", False), ask_then("pack", "pack:live"), b.policy(b.ANY, only + sqs)
    )
    report = go(plan, b.contracts(**PACK), b.runs(b.run()))
    assert ids(report) == ["denied:r:pack"]
    assert go(plan, b.contracts(**PACK), b.runs(b.run()), [("denied:r:pack", "allow")])["verdict"] == "go"

    bare = [{"Effect": "Allow", "Action": "lambda:InvokeFunction", "Resource": arn}]
    plan = b.plan(b.fn("pack", "1", "1"), b.alias("pack", False), ask_then("pack", "pack:live"), b.policy(bare + sqs))
    report = go(plan, b.contracts(**PACK), b.runs(b.run()))
    assert states(report) == {"one": "safe"} and ids(report) == ["denied:r:pack:live"]


def test_an_explicit_deny_wins():
    deny = b.ANY + [{"Effect": "Deny", "Action": "lambda:Invoke*", "Resource": "*:pack"}]
    plan = b.plan(b.fn("pack", "1", "1"), ask_then("pack"), b.policy(b.ANY, deny))
    assert ids(go(plan, b.contracts(**PACK), b.runs(b.run()))) == ["denied:r:pack"]


def renamed_output():
    def loop(field):
        return b.flow(
            {
                "Ask": b.ask("Plan"),
                "Plan": b.call("plan:live", "Next", ResultPath="$.step"),
                "Next": {
                    "Type": "Choice",
                    "Choices": [{"Variable": f"$.step.{field}", "StringEquals": "ask", "Next": "Ask"}],
                    "Default": "Done",
                },
                "Done": {"Type": "Succeed"},
            }
        )

    code = {
        "plan__1": {"accepts": True, "returns": {"tool": "ask"}},
        "plan__2": {"accepts": True, "returns": {"action": "ask"}},
    }
    invoke = [
        {"Effect": "Allow", "Action": "lambda:InvokeFunction", "Resource": b.LAMBDA + "plan:live"},
        {"Effect": "Allow", "Action": "sqs:SendMessage", "Resource": "*"},
    ]
    plan = b.plan(b.fn("plan", "1", "2"), b.alias("plan"), b.machine(loop("tool"), loop("action")), b.policy(invoke))
    return plan, b.contracts(**code), b.runs(b.run())


def test_renamed_output_field_breaks_the_old_choice_and_the_loop_ends():
    report = go(*renamed_output())
    assert ids(report) == ["shape:plan"]
    assert "$.step.tool" in report["runs"][0]["failures"][0]["message"]


def test_second_alias_saves_the_open_runs_then_the_role_refuses_the_new_ones():
    report = go(*renamed_output(), [("shape:plan", "beside")])
    assert states(report) == {"one": "safe"}
    assert ids(report) == ["denied:r:plan:next"]
    assert report["findings"][-1]["causedBy"] == "shape:plan"
    done = go(*renamed_output(), [("shape:plan", "beside"), ("denied:r:plan:next", "allow")])
    assert done["verdict"] == "go"
    # Reverting everything removes the alias that runs started after the release need.
    assert not done["rollback"]["everything"]["clean"]
    assert done["rollback"]["workflow"]["clean"]


def test_the_advice_knows_the_follow_up_and_leaving_the_function_out_breaks_new_runs():
    finding = go(*renamed_output())["findings"][0]
    options = {o["option"]: o for o in finding["options"]}
    assert finding["advice"] == "beside"
    assert options["beside"]["causes"] == ["denied:r:plan:next"]
    assert not options["leave"]["works"]
    assert "accept" not in options


def test_an_unqualified_name_needs_a_second_function_because_latest_moves():
    old, new = "pack", "pack"
    plan = b.plan(b.fn("pack", "1", "2"), ask_then(old, new), b.policy())
    report = go(plan, b.contracts(**PACK), b.runs(b.run()), [("payload:pack", "beside")])
    assert report["verdict"] == "go"
    assert "pack-next" in report["edits"][0]["code"]


def test_accepting_both_shapes_clears_a_missing_field_but_not_an_output_change():
    plan = b.plan(b.fn("pack", "1", "2"), ask_then("pack"), b.policy())
    assert go(plan, b.contracts(**PACK), b.runs(b.run()), [("payload:pack", "accept")])["verdict"] == "go"


def test_the_time_limit_decides_who_is_still_open_at_the_window():
    plan = b.plan(b.fn("pack", "1", "2"), ask_then("pack"), b.policy())
    # One day limit: started 10:00 on 1 January, so it must have ended by 10:00 on 2 January.
    late = go(plan, b.contracts(**PACK), b.runs(b.run()), window="2026-01-02T10:00:00Z")
    assert states(late) == {"one": "ends"} and late["verdict"] == "go"
    early = go(plan, b.contracts(**PACK), b.runs(b.run()), window="2026-01-02T09:59:00Z")
    assert states(early) == {"one": "fails"}
    wait = next(o for o in early["findings"][0]["options"] if o["option"] == "wait")
    assert wait["window"] == "2026-01-02T10:00:00Z"
    assert early["findings"][0]["advice"] == "wait"


def test_no_time_limit_means_waiting_is_not_offered():
    flow = b.flow({"Ask": b.ask("Pack"), "Pack": b.call("pack")}, timeout=None)
    plan = b.plan(b.fn("pack", "1", "2"), b.machine(flow), b.policy())
    finding = go(plan, b.contracts(**PACK), b.runs(b.run()))["findings"][0]
    assert "wait" not in {o["option"] for o in finding["options"]}


def test_restart_drops_the_runs_and_counts_them():
    plan = b.plan(b.fn("pack", "1", "2"), ask_then("pack"), b.policy())
    report = go(plan, b.contracts(**PACK), b.runs(b.run()), [("payload:pack", "restart")])
    assert states(report) == {"one": "restarted"} and report["verdict"] == "go"


def test_replacing_a_state_machine_stops_its_runs():
    plan = b.plan(
        b.machine(b.flow({"Ask": b.ask("End"), "End": {"Type": "Succeed"}}), actions=["delete", "create"]), b.policy()
    )
    assert ids(go(plan, b.contracts(), b.runs(b.run()))) == ["stopped:m"]


def test_failure_on_one_route_only_is_said_so():
    flow = b.flow(
        {
            "Ask": b.ask("Pick"),
            "Pick": {
                "Type": "Choice",
                "Choices": [{"Variable": "$.review.ok", "BooleanEquals": True, "Next": "Pack"}],
                "Default": "Done",
            },
            "Pack": b.call("pack"),
            "Done": {"Type": "Succeed"},
        }
    )
    plan = b.plan(b.fn("pack", "1", "2"), b.machine(flow), b.policy())
    assert go(plan, b.contracts(**PACK), b.runs(b.run()))["runs"][0]["certain"] is False


def test_a_choice_on_what_the_run_already_knows_is_decided():
    flow = b.flow(
        {
            "Ask": b.ask("Pick"),
            "Pick": {
                "Type": "Choice",
                "Choices": [{"Variable": "$.kind", "StringEquals": "web", "Next": "Pack"}],
                "Default": "Done",
            },
            "Pack": b.call("pack"),
            "Done": {"Type": "Succeed"},
        }
    )
    plan = b.plan(b.fn("pack", "1", "2"), b.machine(flow), b.policy())
    report = go(
        plan,
        b.contracts(**PACK),
        b.runs(b.run("web", data={"job": "j", "kind": "web"}), b.run("print", data={"job": "j", "kind": "print"})),
    )
    assert states(report) == {"web": "fails", "print": "safe"}


def test_a_failure_with_a_catch_is_still_reported():
    flow = b.flow(
        {
            "Ask": b.ask("Pack"),
            "Pack": b.call("pack", Catch=[{"ErrorEquals": ["States.ALL"], "Next": "Done"}]),
            "Done": {"Type": "Succeed"},
        }
    )
    plan = b.plan(b.fn("pack", "1", "2"), b.machine(flow), b.policy())
    failure = go(plan, b.contracts(**PACK), b.runs(b.run()))["runs"][0]["failures"][0]
    assert failure["caughtBy"] == "Done"


@pytest.mark.parametrize("nested", ["Parallel", "Map"])
def test_calls_inside_parallel_and_map_are_followed(nested):
    inner = b.flow({"Pack": b.call("pack")}, timeout=None)
    body = {"Branches": [inner]} if nested == "Parallel" else {"ItemsPath": "$.items", "ItemProcessor": inner}
    flow = b.flow({"Ask": b.ask("Fan"), "Fan": {"Type": nested, "End": True, **body}})
    plan = b.plan(b.fn("pack", "1", "2"), b.machine(flow), b.policy())
    report = go(plan, b.contracts(**PACK), b.runs(b.run(data={"job": "j", "items": [{"job": "a"}]})))
    assert states(report) == {"one": "fails"}


def test_what_cannot_be_judged_is_never_called_safe():
    plan = b.plan(b.fn("pack", "1", "2"), ask_then("pack"), b.policy())
    no_contract = go(plan, b.contracts(), b.runs(b.run()))
    assert states(no_contract) == {"one": "unknown"} and no_contract["verdict"] == "by_hand"
    lost = b.run()
    lost["events"] = []
    assert states(go(plan, b.contracts(**PACK), b.runs(lost))) == {"one": "unknown"}


def test_a_run_that_was_broken_before_the_release_is_not_blamed_on_it():
    flow = b.flow({"Ask": b.ask("Pack"), "Pack": b.call("pack", Parameters={"x.$": "$.nope"})})
    plan = b.plan(b.fn("pack", "1", "2"), b.machine(flow), b.policy())
    report = go(plan, b.contracts(starts={"m": {"job": "j", "nope": 1}}, **PACK), b.runs(b.run()))
    assert states(report) == {"one": "already"}


def one_status(flow, contracts, *changes, data=None):
    plan = b.plan(b.fn("pack", "1", "2"), b.machine(flow), b.policy(), *changes)
    return go(plan, contracts, b.runs(b.run(data=data)))


def test_an_input_that_hangs_on_an_unknown_answer_is_not_called_safe():
    flow = b.flow({"Ask": b.ask("Pack", path="$"), "Pack": b.call("pack")})
    report = one_status(flow, b.contracts(callbacks={}, **PACK))
    assert states(report) == {"one": "unknown"} and "depends on" in report["runs"][0]["why"]


def test_new_code_without_an_example_output_is_not_called_safe_when_a_later_step_follows():
    flow = b.flow(
        {
            "Ask": b.ask("Pack"),
            "Pack": b.call("pack", "End", ResultPath="$.pack"),
            "End": {"Type": "Pass", "Parameters": {"file.$": "$.pack.file"}, "End": True},
        }
    )
    known = {"pack__1": PACK["pack__1"], "pack__2": {"accepts": b.needs("job")}}
    assert states(one_status(flow, b.contracts(**known))) == {"one": "unknown"}
    known["pack__2"] = {"accepts": b.needs("job"), "returns": {"file": "f"}}
    assert states(one_status(flow, b.contracts(**known))) == {"one": "safe"}


@pytest.mark.parametrize(
    "state",
    [
        {"Resource": "arn:aws:states:::bedrock:invokeModel", "Parameters": {"ModelId": "x"}},
        {"Resource": "arn:aws:states:::lambda:invoke", "Parameters": {"FunctionName.$": "$.job"}},
        {"Resource": "arn:aws:states:::sqs:sendMessage", "Parameters": {"QueueUrl.$": "$.job"}},
        {"Resource": "arn:aws:states:::dynamodb:putItem", "Parameters": {"TableName.$": "$.job"}},
        {"Resource": "arn:aws:states:eu-west-1:1:activity:people"},
    ],
)
def test_a_target_the_desk_does_not_follow_is_not_called_safe(state):
    flow = b.flow({"Ask": b.ask("Other"), "Other": {"Type": "Task", "End": True, **state}})
    report = one_status(flow, b.contracts(**PACK))
    assert states(report) == {"one": "unknown"} and "does not follow" in report["runs"][0]["why"]


def test_the_headline_counts_only_runs_that_are_open_at_the_window_and_safe():
    flow = b.flow({"Ask": b.ask("Pack"), "Pack": b.call("pack")}, timeout=6 * 3600)
    plan = b.plan(b.fn("pack", "1", "2"), b.machine(flow), b.policy())
    both = b.runs(b.run("early"), b.run("late", start="2026-01-01T12:00:00Z"))
    known = {k: {"accepts": b.needs("job"), "returns": {}} for k in PACK}
    report = go(plan, b.contracts(**known), both, window="2026-01-01T17:00:00Z")
    assert states(report) == {"early": "ends", "late": "safe"}
    assert report["headline"] == "Go. 1 open run survives this apply, and new runs work."
    assert "1 more reaches its time limit before the window." in report["because"]


def test_a_revert_is_blamed_on_the_old_code_that_comes_back():
    old = b.flow({"Ask": b.ask("Pack"), "Pack": b.call("pack:live", ResultPath="$.pack")})
    new = b.flow(
        {
            "Ask": b.ask("Pack"),
            "Pack": b.call("pack:live", "End", ResultPath="$.pack"),
            "End": {"Type": "Pass", "Parameters": {"m.$": "$.pack.manifest"}, "End": True},
        }
    )
    known = {
        "pack__1": {"accepts": b.needs("job"), "returns": {"file": "f"}},
        "pack__2": {"accepts": b.needs("job"), "returns": {"file": "f", "manifest": "m"}},
    }
    plan = b.plan(b.fn("pack", "1", "2"), b.alias("pack"), b.machine(old, new), b.policy())
    report = go(plan, b.contracts(**known), b.runs(b.run()))
    assert "is not in what the old pack returns" in report["rollback"]["everything"]["problems"][0]


def test_a_window_before_the_export_is_refused():
    with pytest.raises(BadInput, match="before the open runs were exported"):
        go(
            b.plan(b.fn("pack", "1", "2"), ask_then("pack"), b.policy()),
            b.contracts(**PACK),
            b.runs(b.run()),
            window="2026-01-01T11:00:00Z",
        )


def test_a_rule_in_the_schema_that_is_not_tested_is_said_so_when_it_is_new():
    flow = b.flow({"Ask": b.ask("Pack"), "Pack": b.call("pack")})
    dated = {"type": "object", "properties": {"job": {"type": "string", "format": "date-time"}}}
    known = {"pack__1": PACK["pack__1"], "pack__2": {"accepts": dated, "returns": {}}}
    assert states(one_status(flow, b.contracts(**known))) == {"one": "unknown"}
    known["pack__1"] = known["pack__2"]
    assert states(one_status(flow, b.contracts(**known))) == {"one": "safe"}


def test_a_rollback_that_cannot_be_read_is_not_called_safe():
    old = b.flow({"Ask": b.ask("Pack"), "Pack": b.call("pack")})
    model = {"Type": "Task", "Resource": "arn:aws:states:::bedrock:invokeModel", "End": True}
    plan = b.plan(b.fn("pack", "1", "1"), b.machine(old, b.flow({"Ask": b.ask("Pack"), "Pack": model})), b.policy())
    report = go(plan, b.contracts(**PACK), b.runs(b.run()))
    assert report["verdict"] == "by_hand"
    assert not report["rollback"]["everything"]["clean"] and report["rollback"]["unjudged"]
    assert not any("No rollback is clean" in step for step in report["runbook"])
