import copy
import json
import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

import build as b
from parkedrun import desk
from parkedrun.main import app
from parkedrun.plan import Role, _matches, allows
from parkedrun.samples import SAMPLES, load

client = TestClient(app)


def own(**changes):
    plan, contracts, runs = load("production")
    return {"plan": plan, "contracts": contracts, "runs": runs, "window": "2026-12-17T18:00:00Z"} | changes


def post(body):
    return client.post("/api/check", json=body)


def test_health_and_sample_files():
    assert client.get("/health").status_code == 200
    assert client.get("/api/samples/production/plan").json()["resource_changes"]
    assert client.get("/api/samples/production/secrets").status_code == 404


def test_own_files_give_the_same_answer_as_the_sample():
    assert post(own()).json() == post({"sample": "production", "window": "2026-12-17T18:00:00Z"}).json()


def test_taking_all_advice_at_once_ends_in_go():
    body = {"sample": "production", "window": "2026-12-17T18:00:00Z", "advise": True}
    report = post(body).json()
    assert report["verdict"] == "go" and len(report["fixes"]) == 7
    again = post({"sample": "production", "window": report["window"], "fixes": report["fixes"]}).json()
    assert again == report


def test_advice_to_wait_moves_the_window():
    report = post({"sample": "production", "window": "2026-12-30T22:00:00Z", "advise": True}).json()
    assert report["window"] == "2026-12-31T08:55:00Z" and report["verdict"] == "go" and not report["fixes"]


def test_an_edit_to_the_contract_changes_the_answer():
    body = own()
    del body["contracts"]["code"]["render-package:2026.51"]["accepts"]["required"][1]
    assert post(body).json()["count"]["fails"] == 10


@pytest.mark.parametrize(
    "change,said",
    [
        ({"plan": {}}, "terraform show -json"),
        ({"plan": {"resource_changes": [3]}}, "plan:"),
        ({"plan": {"resource_changes": []}}, "aws_sfn_state_machine"),
        ({"contracts": {"code": []}}, "contracts:"),
        ({"contracts": {"code": {"a:1": {"accepts": {"type": "nonsense"}}}}}, "a:1"),
        ({"runs": {"executions": [{}]}}, "execution 1"),
        ({"window": "tonight"}, "window"),
        ({"plan": None}, "three files"),
    ],
)
def test_wrong_input_is_refused_with_a_reason(change, said):
    answer = post(own(**change))
    assert answer.status_code == 422 and said in answer.json()["error"]


def test_hostile_contracts_do_not_hold_the_server():
    for schema in (
        {"$ref": "#"},
        {"properties": {"job": {"pattern": "(a+)+$"}}, "patternProperties": {"(a+)+$": True}},
        {"$ref": "http://127.0.0.1:9/schema.json"},
    ):
        body = own()
        body["contracts"]["code"]["render-package:2026.51"]["accepts"] = schema
        assert post(body).status_code == 422


def test_too_large_a_body_is_refused():
    assert client.post("/api/check", content=b"x" * 3_000_001).status_code == 413


def test_iam_wildcards():
    assert _matches("arn:*:function:pack*", "arn:aws:lambda:function:pack:live")
    assert not _matches("arn:*:function:pack", "arn:aws:lambda:function:pack:live")
    assert _matches("lambda:Invoke?unction", "lambda:InvokeFunction")
    assert not _matches("*a" * 200, "a" * 199 + "b")


def test_a_condition_is_neither_yes_nor_no():
    rule = b.ANY[0] | {"Condition": {"Bool": {"x": "true"}}}
    assert allows(Role([rule]), "lambda:InvokeFunction", "arn") is None
    assert allows(Role([rule, *b.ANY]), "lambda:InvokeFunction", "arn") is True


def test_checks_do_not_change_their_input():
    files = load("production")
    kept = copy.deepcopy(files)
    from parkedrun.desk import check

    check(*files, None, [("payload:render-package", "accept"), ("shape:plan-step", "beside")])
    assert files == kept


def command(*words, **env):
    return subprocess.run(
        [sys.executable, "-m", *words], capture_output=True, text=True, env=os.environ | {"PYTHONPATH": "src"} | env
    )


def test_the_command_line_blocks_a_pipeline():
    files = [str(SAMPLES["production"] / f"{p}.json") for p in ("plan", "contracts", "runs")]
    held = command("parkedrun", *files, "--window", "2026-12-17T18:00:00Z")
    assert held.returncode == 1 and "15 of 22" in held.stdout
    assert command("parkedrun", *files[:2], "missing.json").returncode == 2
    staging = [str(SAMPLES["staging"] / f"{p}.json") for p in ("plan", "contracts", "runs")]
    assert command("parkedrun", *staging).returncode == 0


def test_the_exporter_writes_what_the_desk_reads(tmp_path):
    """Against a stand-in for the AWS CLI that answers in its format."""
    flow = json.dumps(b.flow({"Ask": b.ask("Pack"), "Pack": b.call("pack")}))
    one = b.run()
    left = {"id": 2, "type": "TaskStateExited", "stateExitedEventDetails": {"name": "Before"}}
    entered = {"id": 1, "type": "TaskStateEntered", "stateEnteredEventDetails": {"name": "Before", "input": "{}"}}
    answers = {
        "list-executions": {"executions": [{k: one[k] for k in one if k != "events"} | {"status": "RUNNING"}]},
        "describe-state-machine-for-execution": {"definition": flow},
        "get-execution-history": {"events": [entered, left, *one["events"]]},
    }
    fake = tmp_path / "aws"
    fake.write_text(f"#!{sys.executable}\nimport json, sys\nprint(json.dumps({answers!r}[sys.argv[2]]))\n")
    fake.chmod(0o755)
    done = command("parkedrun.export_runs", one["stateMachineArn"], PATH=f"{tmp_path}:{os.environ['PATH']}")
    assert done.returncode == 0, done.stderr
    runs = json.loads(done.stdout) | {"exportedAt": "2026-01-01T12:00:00Z"}
    plan = b.plan(b.fn("pack", "1", None), b.machine(json.loads(flow)), b.policy())
    answer = post({"plan": plan, "contracts": b.contracts(), "runs": runs, "window": "2026-01-01T18:00:00Z"}).json()
    assert [r["status"] for r in answer["runs"]] == ["fails"]


def test_all_advice_together_gets_one_time_budget(monkeypatch):
    seen = []
    real = desk.check

    def slow(*args, **more):
        seen.append(more["budget"])
        return real(*args, **more)

    monkeypatch.setattr(desk, "check", slow)
    desk.take_advice(*load("production"), "2026-12-17T18:00:00Z", [])
    assert len(seen) > 1 and len({id(one) for one in seen}) == 1


def test_a_request_of_the_wrong_shape_gets_a_plain_sentence():
    answer = post({"sample": "production", "fixes": "all"})
    assert answer.status_code == 422 and "fixes" in answer.json()["error"]
