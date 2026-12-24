"""Expected values were worked out by hand from the sample events and the API's own rules for ResourcesToSkip."""
import json

import pytest

from stackrescue import samples
from stackrescue.engine import ADVICE, analyse, check_next_deploy
from stackrescue.errors import InputError

DATA = "parcel-map-prod-DataStack-1K4X9QW2ZB7T"
TILES = "parcel-map-prod-TilesStack-8ZT3M5LRC1VD"
DB, INDEXER, EXPORTER = f"{DATA}.Database", f"{TILES}.TileIndexer", f"{TILES}.TileExporter"
ALARM = f"{TILES}.TileExporterAlarm"


def run(sample, *rounds, **draft):
    s = samples.load(sample)
    return analyse(s["events"], s["templates"], list(rounds), draft or None)


def actions(result):
    return {r["token"]: r["action"] for r in result["red"]}


# The verdict on each red resource


def test_database_upgrade_skips_two_repairs_one_and_leaves_three_alone():
    r = run("parcel-map")
    assert actions(r) == {
        DB: "skip", INDEXER: "skip", EXPORTER: "repair", ALARM: "leave", "DataStack": "leave", "TilesStack": "leave",
    }
    assert r["plan"]["skip"] == [DB, INDEXER]
    assert r["plan"]["repair"] == [EXPORTER]


def test_first_failure_is_named_not_the_cancelled_or_nested_echo():
    cause = run("parcel-map")["cause"]
    assert (cause["stack"], cause["logical"]) == (TILES, "TileService")


def test_repair_names_the_missing_build_from_the_old_template():
    row = next(r for r in run("parcel-map")["red"] if r["token"] == EXPORTER)
    assert "s3://parcel-map-builds/exporter/2026.10.2.zip" in row["how"]


def test_nothing_to_skip_when_the_failures_are_a_permission_and_a_daily_limit():
    r = run("alert-fanout")
    assert actions(r) == {"AlertTable": "wait", "FanoutFunction": "repair", "FanoutMapping": "leave"}
    assert r["plan"]["skip"] == []
    row = next(x for x in r["red"] if x["token"] == "FanoutFunction")
    assert "lambda:UpdateFunctionConfiguration" in row["how"] and "cfn-deploy" in row["how"]


# The dry run


def test_skipping_everything_red_is_refused_and_changes_nothing():
    everything = {"skip": [DB, INDEXER, EXPORTER, ALARM, "DataStack", "TilesStack"], "done": []}
    r = run("parcel-map", everything)
    last = r["rounds"][-1]
    assert last["status"] == "REFUSED"
    assert {e["token"] for e in last["errors"]} == {ALARM, "DataStack", "TilesStack"}
    assert r["state"] == "UPDATE_ROLLBACK_FAILED" and r["plan"]["skip"] == [DB, INDEXER]


def test_failure_then_recovery():
    first = {"skip": [DB, INDEXER], "done": []}
    r = run("parcel-map", first)
    assert r["rounds"][0]["status"] == "UPDATE_ROLLBACK_FAILED"
    assert [f["token"] for f in r["rounds"][0]["failed"]] == [EXPORTER]
    assert actions(r)[EXPORTER] == "repair" and DB not in actions(r)
    r = run("parcel-map", first, {"skip": [], "done": [EXPORTER]})
    assert r["state"] == "UPDATE_ROLLBACK_COMPLETE"
    assert [m["token"] for m in r["after"]["out_of_line"]] == [DB, INDEXER]


def test_already_skipped_resource_cannot_be_named_again():
    r = run("parcel-map", {"skip": [DB, INDEXER], "done": []}, {"skip": [DB], "done": [EXPORTER]})
    assert r["rounds"][1]["status"] == "REFUSED"


def test_logical_id_of_the_child_is_refused_with_the_right_name():
    r = run("parcel-map", {"skip": ["DataStack.Database"], "done": []})
    assert DB in r["rounds"][0]["errors"][0]["why"]


def test_deleted_launch_template_needs_two_rounds():
    r = run("geo-workers")
    assert r["plan"]["skip"] == ["WorkerTemplate"]
    assert r["plan"]["next_failures"] == ["WorkerGroup"]
    first, second = {"skip": ["WorkerTemplate"], "done": []}, {"skip": ["WorkerGroup"], "done": []}
    # WorkerGroup is red from the start, but it failed on the way forward, so it cannot be skipped yet.
    assert run("geo-workers", {"skip": ["WorkerTemplate", "WorkerGroup"], "done": []})["rounds"][0]["status"] == "REFUSED"
    r = run("geo-workers", first)
    assert r["state"] == "UPDATE_ROLLBACK_FAILED" and actions(r)["WorkerGroup"] == "skip"
    assert run("geo-workers", first, second)["state"] == "UPDATE_ROLLBACK_COMPLETE"


def test_wait_and_permission_resolve_without_a_skip():
    r = run("alert-fanout", {"skip": [], "done": ["AlertTable", "FanoutFunction"]})
    assert r["state"] == "UPDATE_ROLLBACK_COMPLETE" and r["after"]["out_of_line"] == []


# What runs in production afterwards


def test_production_is_left_on_mixed_versions():
    r = run("parcel-map", {"skip": [DB, INDEXER], "done": [EXPORTER]})
    runs = {row["token"]: row["runs"] for row in r["after"]["runs"]}
    assert runs[DB] == "new" and runs[INDEXER] == "new"
    assert runs[f"{TILES}.TileService"] == "old" and runs[EXPORTER] == "old"
    risks = " ".join(r["after"]["risks"])
    # Reaches the database only through a parameter that the parent stack fills from a child output.
    assert "TileExporter" in risks and "14.12 → 16.4" in risks
    # The database stays on the parameter group that clean-up will try to delete.
    assert "parcel-map-prod-datastack-databaseparameters-z8k3" in risks


def test_the_other_ways_out_are_compared():
    options = {o["id"]: o for o in run("parcel-map")["options"]}
    assert options["nothing"]["result"] == "UPDATE_ROLLBACK_FAILED"
    assert options["all_red"]["result"] == "REFUSED"
    assert options["all_allowed"]["out_of_line"] == 3
    assert options["plan"]["out_of_line"] == 2 and options["plan"]["result"] == "UPDATE_ROLLBACK_COMPLETE"
    assert "Database" in options["delete"]["text"] and "TileQueue" in options["delete"]["text"]


# The next deploy


def gate(sample, rounds, candidates=None):
    s = samples.load(sample)
    return check_next_deploy(s["events"], s["templates"], rounds, candidates or {})


DONE = [{"skip": [DB, INDEXER], "done": [EXPORTER]}]


def test_next_deploy_is_blocked_until_the_template_matches_what_runs():
    g = gate("parcel-map", DONE)
    assert not g["clear"]
    assert {(p["token"], p["setting"]) for p in g["problems"]} == {
        (DB, "EngineVersion"), (f"{DATA}.DatabaseParameters", "Family"), (INDEXER, "Runtime"), (INDEXER, "Code.S3Key"),
    }


def test_patch_clears_the_next_deploy_and_touches_nothing_else():
    r = run("parcel-map", *DONE)
    patches = {p["stack"]: p for p in r["after"]["patches"]}
    g = gate("parcel-map", DONE, {k: p["text"] for k, p in patches.items()})
    assert g["clear"], g
    data, tiles = patches[DATA]["text"], patches[TILES]["text"]
    assert '"16.4"' in data and "Family: postgres16" in data
    assert "# The family has to match" in data
    # The exporter was rolled back, so its old build stays in the template.
    assert "exporter/2026.10.2.zip" in tiles and "indexer/2026.11.1.zip" in tiles and "VisibilityTimeout: 60" in tiles


def test_hand_edit_that_misses_one_setting_is_still_blocked():
    # Correcting only the engine version would send a postgres14 parameter group to a version 16 database.
    before = samples.load("parcel-map")["templates"]
    data = before[DATA]["before"].replace('"14.12"', '"16.4"')
    g = gate("parcel-map", DONE, {DATA: data})
    assert {p["token"] for p in g["problems"]} == {f"{DATA}.DatabaseParameters", INDEXER}


def test_further_upgrade_is_not_mistaken_for_the_running_version():
    before = samples.load("parcel-map")["templates"]
    g = gate("parcel-map", DONE, {DATA: before[DATA]["before"].replace('"14.12"', '"17.2"')})
    p = next(p for p in g["problems"] if p["token"] == DB)
    assert p["template"] == "17.2" and p["running"] == "16.4"


def test_deleted_resource_gets_a_new_name_so_it_is_created_again():
    rounds = [{"skip": ["WorkerTemplate"], "done": []}, {"skip": ["WorkerGroup"], "done": []}]
    assert not gate("geo-workers", rounds)["clear"]
    patch = run("geo-workers", *rounds)["after"]["patches"][0]["text"]
    assert "  WorkerTemplateV2:\n" in patch and "!Ref WorkerTemplateV2" in patch
    assert "!GetAtt WorkerTemplateV2.LatestVersionNumber" in patch
    assert gate("geo-workers", rounds, {"geo-workers-staging": patch})["clear"]
    half = samples.load("geo-workers")["templates"]["geo-workers-staging"]["before"].replace(
        "  WorkerTemplate:", "  WorkerTemplateV2:")
    problems = gate("geo-workers", rounds, {"geo-workers-staging": half})["problems"]
    assert any("WorkerTemplate" in p["why"] and p["token"] == "WorkerGroup" for p in problems)


def test_json_templates_are_patched_too():
    s = samples.load("parcel-map")
    before = {"Resources": {"Database": {"Type": "AWS::RDS::DBInstance", "Properties": {"EngineVersion": "14.12"}}}}
    after = {"Resources": {"Database": {"Type": "AWS::RDS::DBInstance", "Properties": {"EngineVersion": "16.4"}}}}
    s["templates"][DATA] = {"before": json.dumps(before, indent="\t"), "attempted": json.dumps(after)}
    r = analyse(s["events"], s["templates"], DONE)
    patch = next(p for p in r["after"]["patches"] if p["stack"] == DATA)
    assert json.loads(patch["text"]) == after


# Rules on single messages


def one(reason, typ="AWS::RDS::DBInstance", physical="db-1", logical="Thing"):
    def ev(sec, status, logical=logical, t=typ, phys=physical, why=None):
        e = {"StackId": "arn:aws:cloudformation:eu-west-1:1:stack/s/1", "StackName": "s", "LogicalResourceId": logical,
             "PhysicalResourceId": phys, "ResourceType": t, "ResourceStatus": status,
             "Timestamp": f"2026-01-01T00:00:{sec:02d}Z"}
        return e | ({"ResourceStatusReason": why} if why else {})

    def own(sec, status, why=None):
        return ev(sec, status, "s", "AWS::CloudFormation::Stack", "arn:aws:cloudformation:eu-west-1:1:stack/s/1", why)

    events = [own(0, "UPDATE_IN_PROGRESS", "User Initiated"), ev(1, "UPDATE_COMPLETE"),
              ev(2, "UPDATE_FAILED", "Other", why="broken"), own(3, "UPDATE_ROLLBACK_IN_PROGRESS"),
              ev(4, "UPDATE_COMPLETE", "Other"), ev(5, "UPDATE_FAILED", why=reason), own(6, "UPDATE_ROLLBACK_FAILED")]
    return analyse(json.dumps({"StackEvents": events[::-1]}), {}, [])


@pytest.mark.parametrize("reason,typ,physical,action", [
    ("Cannot upgrade postgres from 16.4 to 14.12", "AWS::RDS::DBInstance", "db-1", "skip"),
    # Same wording, but going up: the path is not offered, which is a different problem.
    ("Cannot upgrade postgres from 12.3 to 16.4", "AWS::RDS::DBInstance", "db-1", "decide"),
    ("Unsupported Kubernetes minor version update from 1.31 to 1.30", "AWS::EKS::Cluster", "maps", "skip"),
    ("Unsupported Kubernetes minor version update from 1.9 to 1.10", "AWS::EKS::Cluster", "maps", "decide"),
    ("Requested storage size (200) cannot be less than the current storage size (400)", "AWS::RDS::DBInstance", "db-1",
     "skip"),
    ("Rate exceeded (Service: Lambda, Status Code: 429)", "AWS::Lambda::Function", "fn", "wait"),
    ("The specified log group does not exist: /maps/tiles", "AWS::Logs::LogGroup", "/maps/tiles", "repair"),
    ("The security group 'sg-0a1b2c3d4e5f60718' does not exist", "AWS::EC2::SecurityGroup", "sg-0a1b2c3d4e5f60718",
     "skip"),
    ("The security group 'sg-0a1b2c3d4e5f60718' does not exist", "AWS::EC2::Instance", "i-0a1b2c3d4e5f60718", "skip"),
    ("Something nobody has seen before", "AWS::RDS::DBInstance", "db-1", "decide"),
    ("Resource update cancelled", "AWS::RDS::DBInstance", "db-1", "leave"),
])
def test_message_rules(reason, typ, physical, action):
    assert one(reason, typ, physical)["red"][0]["action"] == action


def test_unknown_failure_is_never_put_in_the_plan():
    r = one("Something nobody has seen before")
    assert r["plan"]["skip"] == [] and not r["plan"]["complete"]


# Input


def test_nested_events_missing_blocks_the_plan_and_says_what_to_fetch():
    s = samples.load("parcel-map")
    first = json.JSONDecoder().raw_decode(s["events"])[0]
    r = analyse(json.dumps(first), {}, [])
    assert not r["plan"]["complete"]
    assert any(f"--stack-name {DATA}" in w["command"] for w in r["warnings"] if w.get("command"))


def test_child_stack_alone_is_told_to_use_the_parent():
    s = samples.load("parcel-map")
    docs, text = [], s["events"]
    while text.strip():
        doc, end = json.JSONDecoder().raw_decode(text)
        docs.append(doc)
        text = text[end:].lstrip()
    r = analyse(json.dumps(docs[1]), {}, [])
    assert not r["plan"]["complete"] and any("parent" in w["text"] for w in r["warnings"])


@pytest.mark.parametrize("status,word", [
    ("ROLLBACK_COMPLETE", "delete"), ("UPDATE_FAILED", "rollback-stack"), ("UPDATE_ROLLBACK_COMPLETE", "healthy"),
    ("UPDATE_ROLLBACK_IN_PROGRESS", "Wait"), ("DELETE_FAILED", "retain"),
])
def test_other_states_get_their_own_advice(status, word):
    arn = "arn:aws:cloudformation:eu-west-1:1:stack/s/1"
    e = {"StackId": arn, "StackName": "s", "LogicalResourceId": "s", "PhysicalResourceId": arn,
         "ResourceType": "AWS::CloudFormation::Stack", "Timestamp": "2026-01-01T00:00:00Z", "ResourceStatus": status}
    r = analyse(json.dumps([e]), {}, [])
    assert r["state"] == status and r["plan"] is None and word in r["advice"]


def test_a_failed_first_create_is_deleted_before_anything_is_retained():
    # The service accepts --retain-resources only for a stack that is already in DELETE_FAILED.
    advice = ADVICE["ROLLBACK_FAILED"]
    assert advice.index("Delete the stack") < advice.index("DELETE_FAILED") < advice.index("--retain-resources")


def test_the_plan_row_names_only_what_the_plan_asks_for():
    text = {n: next(o["text"] for o in run(n)["options"] if o["id"] == "plan") for n in samples.TITLES}
    assert text == {"parcel-map": "Repair 1, skip 2.", "geo-workers": "Skip 1, then skip 1 more in round 2.",
                    "alert-fanout": "Repair 1, wait for 1, skip nothing."}


@pytest.mark.parametrize("text", ["", "nope", "{}", "[]", "[1]", '{"StackEvents": [{}]}', "[" * 100_000, '{"a":' * 50_000])
def test_bad_events_are_refused_with_a_reason(text):
    with pytest.raises(InputError):
        analyse(text, {}, [])


@pytest.mark.parametrize("text", ["a: &x 1\nb: *x", "[" * 5_000, "Resources: [1]", "Resources:\n  A: 1", "x: [", "just text",
                                  "Resources: {}\nResources: {}"])
def test_bad_templates_are_refused_with_the_stack_name(text):
    s = samples.load("geo-workers")
    s["templates"]["geo-workers-staging"]["before"] = text
    with pytest.raises(InputError, match="geo-workers-staging"):
        analyse(s["events"], s["templates"], [])


def test_command_follows_the_state_after_each_dry_run():
    refused = run("parcel-map", {"skip": [DB, "DataStack"], "done": []})
    assert "DataStack \\" in refused["command"] + " \\" and INDEXER not in refused["command"]
    failed = run("parcel-map", {"skip": [DB, INDEXER], "done": []})
    assert "--resources-to-skip" not in failed["command"]
    assert run("geo-workers", {"skip": ["WorkerTemplate"], "done": []})["command"].endswith("--resources-to-skip WorkerGroup")


def test_runbook_sets_the_region_for_both_cli_versions():
    script = run("parcel-map")["runbook"]
    assert "AWS_REGION=us-east-1" in script and "AWS_DEFAULT_REGION=us-east-1" in script


def test_deleted_resource_without_templates_warns_about_a_later_failure():
    r = analyse(samples.load("geo-workers")["events"], {}, [])
    assert any("point to WorkerTemplate" in w["text"] for w in r["warnings"])


def test_changed_image_inside_a_list_is_shown_as_one_setting():
    r = run("parcel-map", *DONE)
    task = next(x for x in r["after"]["runs"] if x["logical"] == "TileTask")
    assert [c["setting"] for c in task["changes"]] == ["ContainerDefinitions.0.Image"]
