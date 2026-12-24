"""The gate on a two-unit estate written by hand: `keys` gives a key, `db` uses it."""

import json

import pytest
from helpers import change, gone, new, plan

from bumpdesk.estate import load
from bumpdesk.gate import Decision, analyse
from bumpdesk.package import moved_block, procedure
from bumpdesk.plan import PlanError, parse_plan

DB_HCL = """
dependency "keys" {
  config_path = "../keys"
  mock_outputs = { arns = { database = "arn:mock" } }
}
inputs = {
  key = dependency.keys.outputs.arns["database"]
}
"""
DB_NEW, Q_NEW = 'aws_kms_key.this["database"]', 'aws_kms_key.this["queues"]'
KEYS = plan(
    gone("aws_kms_key.a", id="1", arn="arn:1"), gone("aws_kms_key.b", id="2", arn="arn:2"),
    new(DB_NEW, ["id", "arn"]), new(Q_NEW, ["id", "arn"]),
    outputs={"arns": ["aws_kms_key.this"]},
)


def db(key="arn:mock", **extra):
    return plan(
        gone("aws_db_instance.this", id="d", identifier="docs", kms_key_id="arn:2", storage_encrypted=True),
        new("aws_db_instance.main", ["id"], identifier="docs", kms_key_id=key, **({"storage_encrypted": True} | extra)),
        resources=[("aws_db_instance.main", {
            "kms_key_id": ["var.key"], "storage_encrypted": ["var.encrypted"], "identifier": []})],
        variables={"key": key, "encrypted": extra.get("storage_encrypted", True)},
    )


def moved(old, address, **values):
    return change(address, ["no-op"], before=values, after=values, previous_address=old)


def estate(db_plan=None):
    return load({
        "prod/keys/tfplan.json": json.dumps(KEYS), "prod/keys/terragrunt.hcl": "inputs = {}\n",
        "prod/db/tfplan.json": json.dumps(db_plan or db()), "prod/db/terragrunt.hcl": DB_HCL,
    })


RIGHT = {"prod/keys": Decision(pairs={DB_NEW: "aws_kms_key.b", Q_NEW: "aws_kms_key.a"})}
SWAPPED = {"prod/keys": Decision(pairs={DB_NEW: "aws_kms_key.a", Q_NEW: "aws_kms_key.b"})}


def judge(decisions, replans=None, db_plan=None):
    """Judge with re-plans that were made for exactly the current change."""
    plans = {u: parse_plan(p) for u, p in (replans or {}).items()}
    first = analyse(estate(db_plan), decisions, {}, lambda *_: None)["units"]
    marks = {u: first[u]["fingerprint"] for u in plans}
    return analyse(estate(db_plan), decisions, marks, lambda u, _: plans.get(u))["units"]


def keys_replan(database, queues):
    return plan(moved(database, DB_NEW), moved(queues, Q_NEW))


def test_the_question_names_who_uses_which_key():
    unit = judge({})["prod/keys"]
    assert unit["status"] == "held"
    by_target = {q["target"]: q for q in unit["questions"]}
    # The live database uses arn:2, which is key b, and its unit asks for arns["database"].
    assert by_target[DB_NEW]["hint"]["source"] == "aws_kms_key.b"
    assert by_target[Q_NEW]["hint"] is None
    assert by_target[DB_NEW]["options"][1]["usedBy"] == ["db: aws_db_instance.this"]


def test_right_pairs_and_a_clean_second_plan_clear_the_unit():
    units = judge(RIGHT, {"prod/keys": keys_replan("aws_kms_key.b", "aws_kms_key.a")})
    assert units["prod/keys"]["status"] == "cleared"
    assert units["prod/db"]["status"] == "ready"


def test_swapped_keys_stay_on_hold_although_terraform_sees_no_deletion():
    units = judge(SWAPPED, {"prod/keys": keys_replan("aws_kms_key.a", "aws_kms_key.b")})
    failed = [c["name"] for c in units["prod/keys"]["checks"] if not c["ok"]]
    assert units["prod/keys"]["status"] == "held"
    assert failed == ["Other units keep what they use"]
    assert units["prod/db"]["status"] == "waiting"


def test_a_prediction_alone_never_clears_a_unit():
    assert judge(RIGHT)["prod/keys"]["status"] == "ready"


def test_a_second_plan_made_for_another_choice_is_out_of_date():
    old = analyse(estate(), SWAPPED, {}, lambda *_: None)["units"]["prod/keys"]["fingerprint"]
    clean = parse_plan(keys_replan("aws_kms_key.b", "aws_kms_key.a"))
    unit = analyse(estate(), RIGHT, {"prod/keys": old}, lambda *_: clean)["units"]["prod/keys"]
    assert unit["stale"] and unit["status"] == "ready"


def test_a_move_that_did_not_arrive_is_refused():
    unit = judge(RIGHT, {"prod/keys": keys_replan("aws_kms_key.a", "aws_kms_key.b")})["prod/keys"]
    assert unit["status"] == "held"
    assert "should come from aws_kms_key.b, but the plan moves aws_kms_key.a there" in unit["reasons"][0]


def test_mock_values_are_named_and_not_judged_as_a_replacement():
    unit = judge({})["prod/db"]
    assert unit["mocks"] == [{"input": "key", "unit": "prod/keys", "output": 'arns["database"]', "value": "arn:mock"}]
    assert unit["mockedAttributes"] == [{"address": "aws_db_instance.main", "attribute": "kms_key_id"}]
    assert unit["forced"] == []


def test_a_second_plan_still_on_mocks_is_refused():
    replans = {"prod/keys": keys_replan("aws_kms_key.b", "aws_kms_key.a"),
               "prod/db": plan(moved("aws_db_instance.this", "aws_db_instance.main"), variables={"key": "arn:mock"})}
    unit = judge(RIGHT, replans)["prod/db"]
    assert [c["name"] for c in unit["checks"] if not c["ok"]] == ["No mock values"]


def test_forced_replacement_names_the_input_and_keeping_it_opens_the_way():
    unencrypted = db(storage_encrypted=False)
    row = judge({}, db_plan=unencrypted)["prod/db"]["forced"][0]
    assert (row["attribute"], row["variable"], row["before"], row["after"]) == (
        "storage_encrypted", "encrypted", "true", "false")
    keep = RIGHT | {"prod/db": Decision(pins=["aws_db_instance.main storage_encrypted"])}
    replans = {"prod/keys": keys_replan("aws_kms_key.b", "aws_kms_key.a"),
               "prod/db": plan(moved("aws_db_instance.this", "aws_db_instance.main"),
                               variables={"key": "arn:2", "encrypted": True})}
    unit = judge(keep, replans, unencrypted)["prod/db"]
    assert unit["pins"] == {"encrypted": True} and unit["status"] == "cleared"
    replans["prod/db"]["variables"]["encrypted"]["value"] = False
    assert judge(keep, replans, unencrypted)["prod/db"]["status"] == "held"


def test_a_real_deletion_needs_a_person_and_a_routine_one_does_not():
    raw = plan(gone("aws_sqs_queue.old", id="q", name="old"),
               change("aws_ecs_task_definition.t", ["delete", "create"], {"cpu": 1}, {"cpu": 2},
                      change={"replace_paths": [["cpu"]]}))
    files = {"queues.json": json.dumps(raw)}
    unit = analyse(load(files), {}, {}, lambda *_: None)["units"]["queues"]
    assert unit["status"] == "held" and len(unit["reasons"]) == 1 and len(unit["routine"]) == 1
    agreed = {"queues": Decision(accepted=["aws_sqs_queue.old"])}
    again = analyse(load(files), agreed, {}, lambda *_: None)["units"]["queues"]
    cleared = analyse(load(files), agreed, {"queues": again["fingerprint"]}, lambda *_: parse_plan(raw))
    assert cleared["units"]["queues"]["status"] == "cleared"


def test_deletion_protection_changes_what_the_failure_looks_like():
    row = change("aws_db_instance.x", ["delete", "create"],
                 {"storage_encrypted": False, "deletion_protection": True}, {"storage_encrypted": True},
                 change={"replace_paths": [["storage_encrypted"]]})
    unit = analyse(load({"a.json": json.dumps(plan(row))}), {}, {}, lambda *_: None)["units"]["a"]
    assert "stops half way" in unit["forced"][0]["guard"]


def test_sensitive_values_never_leave_the_plan():
    row = change("aws_db_instance.x", ["delete", "create"], {"username": "hunter2"}, {"username": "hunter3"},
                 change={"replace_paths": [["username"]], "before_sensitive": {"username": True}})
    out = json.dumps(analyse(load({"a.json": json.dumps(plan(row))}), {}, {}, lambda *_: None))
    assert "hunter" not in out and "(sensitive)" in out


def test_a_missing_dependency_plan_holds_what_comes_after():
    units = analyse(load({"prod/db/p.json": json.dumps(db()), "prod/db/terragrunt.hcl": DB_HCL}), {}, {},
                    lambda *_: None)["units"]
    assert units["prod/keys"]["status"] == "held" and units["prod/db"]["status"] == "waiting"


def test_units_that_depend_on_each_other_are_refused():
    loop = 'dependency "x" {\n  config_path = "../%s"\n}\n'
    with pytest.raises(PlanError, match="circle"):
        load({"a/p.json": json.dumps(KEYS), "a/terragrunt.hcl": loop % "b",
              "b/p.json": json.dumps(KEYS), "b/terragrunt.hcl": loop % "a"})


def test_procedure_says_not_cleared_until_it_is_and_the_way_back_is_the_reverse():
    result = analyse(estate(), RIGHT, {}, lambda *_: None)
    assert "NOT CLEARED. 2 of 2" in procedure(result)
    moves = result["units"]["prod/db"]["moves"]
    assert "from = aws_db_instance.this\n      to   = aws_db_instance.main" in moved_block(moves)
    assert "from = aws_db_instance.main\n      to   = aws_db_instance.this" in moved_block(moves, reverse=True)
