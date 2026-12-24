"""Ways a plan can look harmless and still must not be cleared, and the one way a pipeline gets to green."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import change, gone, new, plan

from bumpdesk.__main__ import main as command_line
from bumpdesk.estate import load
from bumpdesk.gate import Decision, analyse
from bumpdesk.main import SAMPLE, app, sample_files
from bumpdesk.package import procedure

client = TestClient(app)
SWAPPED, RIGHT = "keys.75f3042fef9f.json", "keys.7d2000affd6b.json"


def judge(raw, decision=None, second=None):
    files = {"a.json": json.dumps(raw)}
    decisions = {"a": decision or Decision()}
    first = analyse(load(files), decisions, {}, lambda *_: None)["units"]["a"]
    if second is None:
        return first
    again = load({"a.json": json.dumps(second)}).units["a"].plan
    return analyse(load(files), decisions, {"a": first["fingerprint"]}, lambda *_: again)["units"]["a"]


@pytest.mark.parametrize("flag", [{"errored": True}, {"complete": False}])
def test_a_failed_or_partial_first_plan_is_not_cleared(flag):
    unit = judge(plan(change("aws_sqs_queue.a", ["update"], {"name": "a"}, {"name": "a"})) | flag)
    assert unit["status"] == "held"


def test_an_object_dropped_from_state_needs_a_person():
    raw = plan(change("aws_db_instance.a", ["forget"], {"id": "a"}))
    unit = judge(raw)
    assert unit["status"] == "held" and "stays in AWS" in unit["reasons"][0]
    assert judge(raw, Decision(accepted=["aws_db_instance.a"]), raw)["status"] == "cleared"


def with_keys_plan(name):
    return sample_files() | {"prod/keys/tfplan.json": (SAMPLE / "replan" / name).read_text()}


def test_a_wrong_moved_block_already_in_the_plan_is_held():
    def keys(name):
        return client.post("/api/analyse", json={"files": with_keys_plan(name)}).json()["units"]["prod/keys"]
    wrong = keys(SWAPPED)
    assert wrong["counts"] == {"add": 0, "change": 0, "destroy": 0}
    assert wrong["status"] == "held" and "documents-db asks for" in " ".join(wrong["reasons"])
    assert keys(RIGHT)["status"] == "cleared"


def test_a_corrected_second_plan_clears_a_wrong_moved_block():
    files = with_keys_plan(SWAPPED)
    mark = client.post("/api/analyse", json={"files": files}).json()["units"]["prod/keys"]["fingerprint"]
    body = {"files": files, "replanned": {"prod/keys": mark}}
    for name, status in ((SWAPPED, "held"), (RIGHT, "cleared")):
        second = {"prod/keys": (SAMPLE / "replan" / name).read_text()}
        unit = client.post("/api/analyse", json=body | {"replanFiles": second}).json()["units"]["prod/keys"]
        assert unit["status"] == status


def test_a_replacement_on_purpose_is_named_in_the_check():
    raw = plan(change("aws_db_instance.a", ["delete", "create"], {"storage_encrypted": False},
                      {"storage_encrypted": True}, change={"replace_paths": [["storage_encrypted"]]}))
    unit = judge(raw, Decision(accepted=["aws_db_instance.a"]), raw)
    check = next(c for c in unit["checks"] if "deleted" in c["name"].lower())
    assert unit["status"] == "cleared"
    assert "aws_db_instance.a" in check["detail"] and "revision" not in check["detail"]


def test_a_plain_update_shows_what_it_changes():
    unit = judge(plan(change("aws_sqs_queue.a", ["update"], {"name": "a", "delay_seconds": 0},
                             {"name": "a", "delay_seconds": 5})))
    assert [(u["attribute"], u["before"], u["after"]) for u in unit["updates"]] == [("delay_seconds", "0", "5")]


DEPENDS = 'dependency "up" {\n  config_path = "../up"\n}\ninputs = {}\n'


def folder(root: Path, up, down):
    for name, raw in (("up", up), ("down", down)):
        (root / name).mkdir()
        (root / name / "tfplan.json").write_text(json.dumps(raw))
        (root / name / "terragrunt.hcl").write_text(DEPENDS if name == "down" else "inputs = {}\n")
    return str(root)


MOVED = plan(change("aws_sqs_queue.b", ["no-op"], {"name": "q"}, {"name": "q"}, previous_address="aws_sqs_queue.a"))


def test_the_pipeline_passes_once_the_unit_before_is_applied(tmp_path):
    applied = plan(change("aws_sqs_queue.up", ["no-op"], {"name": "u"}, {"name": "u"}))
    assert command_line(folder(tmp_path, applied, MOVED)) == 0


@pytest.mark.parametrize("pending", [
    plan(change("aws_sqs_queue.up", ["update"], {"name": "u"}, {"name": "u", "delay_seconds": 1})),
    MOVED,
    plan() | {"output_changes": {"arn": {"actions": ["create"]}}},
])
def test_the_pipeline_waits_while_the_unit_before_has_changes(tmp_path, pending):
    assert command_line(folder(tmp_path, pending, MOVED)) == 1


@pytest.mark.parametrize("raw", [
    json.dumps(plan(gone("aws_sqs_queue.\ud800", id="1"))),
    json.dumps(plan(new("aws_sqs_queue.a", n=float("nan")))),
])
def test_text_that_cannot_be_sent_back_is_refused_in_words(raw):
    answer = client.post("/api/analyse", json={"files": {"a.json": raw}})
    assert answer.status_code == 422 and "a.json" in answer.json()["detail"]


def test_the_procedure_says_that_a_loss_on_purpose_does_not_come_back():
    raw = plan(gone("aws_sqs_queue.old", id="q", name="old"))
    files, agreed = {"a.json": json.dumps(raw)}, {"a": Decision(accepted=["aws_sqs_queue.old"])}
    assert "does not bring back" in procedure(analyse(load(files), agreed, {}, lambda *_: None))
    assert "does not bring back" not in procedure(analyse(load(files), {}, {}, lambda *_: None))


@pytest.mark.parametrize("raw", [b"hi", b"\xff\xfe", json.dumps({
    "format_version": "1.2", "configuration": {"root_module": 4}, "resource_changes": [
        {"address": "a.b", "type": "a", "name": "b", "change": {"actions": ["create"], "after": {}}}]}).encode()])
def test_the_pipeline_ends_with_2_on_a_file_it_cannot_read(tmp_path, raw):
    (tmp_path / "a.json").write_bytes(raw)
    assert command_line(str(tmp_path)) == 2
