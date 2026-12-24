"""The whole path on plans that real Terraform wrote, over HTTP."""

import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from bumpdesk.main import app, recorded, sample_files

client = TestClient(app)
DATABASE, QUEUES = 'aws_kms_key.this["database"]', 'aws_kms_key.this["queues"]'
RIGHT = {DATABASE: "aws_kms_key.secondary", QUEUES: "aws_kms_key.primary"}
SWAPPED = {DATABASE: "aws_kms_key.primary", QUEUES: "aws_kms_key.secondary"}
PIN = "module.postgres.aws_db_instance.main storage_encrypted"


def post(path, status=200, **body):
    answer = client.post(path, json=body)
    assert answer.status_code == status, answer.text
    return answer.json()


def decisions(pairs, pin):
    return {"prod/keys": {"pairs": pairs}, "prod/audit-db": {"pins": [PIN] if pin else []}}


def rounds(choice, n):
    result = {"replanned": {}}
    for _ in range(n):
        result = post("/api/replan", decisions=choice, replanned=result["replanned"])
    return result


def statuses(result):
    return {u["name"]: u["status"] for u in result["units"].values()}


def test_first_view():
    result = post("/api/analyse")
    assert result["waves"] == [["prod/keys", "prod/network"], ["prod/audit-db", "prod/documents-db", "prod/queues"],
                               ["prod/delivery-workers"]]
    assert statuses(result) == {"keys": "held", "network": "ready", "audit-db": "waiting", "documents-db": "waiting",
                                "queues": "waiting", "delivery-workers": "waiting"}
    destroyed = sum(
        "delete" in c["change"]["actions"] for p, t in sample_files().items() if p.endswith(".json")
        for c in json.loads(t)["resource_changes"]
    )
    assert result["totals"]["destroy"] == destroyed
    network = {m["to"]: m["from"] for m in result["units"]["prod/network"]["moves"]}
    # The old list starts with zone b, so position 0 is not zone a.
    assert network['aws_nat_gateway.egress["us-east-1a"]'] == "aws_nat_gateway.this[1]"
    assert network['aws_eip.egress["us-east-1a"]'] == "aws_eip.nat[1]"
    hints = {q["target"]: q["hint"]["source"] for q in result["units"]["prod/keys"]["questions"]}
    assert hints == RIGHT


def test_right_choices_clear_the_release_in_three_rounds():
    result = rounds(decisions(RIGHT, pin=True), 3)
    assert set(statuses(result).values()) == {"cleared"}


@pytest.mark.parametrize("unit", ["network", "keys", "audit-db", "documents-db", "queues", "delivery-workers"])
def test_the_prediction_is_what_terraform_then_said(unit):
    result = rounds(decisions(RIGHT, pin=True), 3)["units"][f"prod/{unit}"]
    replan = recorded(f"prod/{unit}", result["fingerprint"])
    assert {(c.previous_address, c.address) for c in replan.changes if c.previous_address} == {
        (m["from"], m["to"]) for m in result["moves"]}
    predicted = {r["address"] for r in result["updates"] + result["routine"]}
    actual = {c.address for c in replan.by_action("update", "replace")}
    open_points = {m["address"] for m in result["mockedAttributes"]}  # named as not judged on the first plan
    # The service follows the new task definition revision, which is only known once that exists.
    assert predicted <= actual <= predicted | open_points | {"aws_ecs_service.workers"}
    assert not replan.by_action("delete", "create")


def test_swapped_keys_are_caught_and_the_next_plan_shows_the_damage():
    result = rounds(decisions(SWAPPED, pin=False), 1)
    keys = result["units"]["prod/keys"]
    assert keys["replanCounts"] == {"add": 0, "change": 0, "destroy": 0}
    assert keys["status"] == "held"
    assert any("kms_key_id" in a["sentence"] and a["unit"] == "prod/documents-db" for a in keys["aftermath"])
    assert statuses(result)["documents-db"] == "waiting"


def test_moving_the_unencrypted_database_is_not_enough():
    result = rounds(decisions(RIGHT, pin=False), 2)
    audit = result["units"]["prod/audit-db"]
    assert audit["status"] == "held"
    assert "is replaced, because storage_encrypted changes" in audit["reasons"][0]
    fixed = post("/api/analyse", decisions=decisions(RIGHT, pin=True), replanned=result["replanned"])
    assert fixed["units"]["prod/audit-db"]["stale"]
    fixed = post("/api/replan", decisions=decisions(RIGHT, pin=True), replanned=result["replanned"])
    assert fixed["units"]["prod/audit-db"]["status"] == "cleared"


def test_changing_the_key_pairs_closes_the_units_after_them():
    done = rounds(decisions(RIGHT, pin=True), 3)["replanned"]
    result = post("/api/analyse", decisions=decisions(SWAPPED, pin=True), replanned=done)
    assert statuses(result)["documents-db"] == "waiting" and result["units"]["prod/documents-db"]["stale"]


def test_two_visitors_do_not_see_each_other():
    rounds(decisions(RIGHT, pin=True), 3)
    assert statuses(post("/api/analyse"))["keys"] == "held"


def test_package():
    result = rounds(decisions(RIGHT, pin=True), 3)
    answer = client.post("/api/package", json={"decisions": decisions(RIGHT, True), "replanned": result["replanned"]})
    z = zipfile.ZipFile(io.BytesIO(answer.content))
    assert "All 6 units are cleared" in z.read("METHOD_OF_PROCEDURE.md").decode()
    assert z.read("prod/audit-db/inputs.patch.hcl").decode() == "storage_encrypted = false\n"
    assert "prod/network/moved.rollback.hcl" in z.namelist()


def test_own_plans_give_the_same_answer_as_the_sample():
    own = post("/api/analyse", files=sample_files())
    assert own["source"] == "upload"
    assert own["units"] == post("/api/analyse")["units"]


def test_own_second_plan_is_checked():
    files = {p: t for p, t in sample_files().items() if "network" in p}
    unit = post("/api/analyse", files=files)["units"]["prod/network"]
    marks = {"prod/network": unit["fingerprint"]}
    same = files["prod/network/tfplan.json"]
    held = post("/api/analyse", files=files, replanned=marks, replanFiles={"prod/network": same})
    assert held["units"]["prod/network"]["status"] == "held"


@pytest.mark.parametrize("text", [
    "", "not json", "[]", "{}", '{"format_version": "1.2"}', '{"format_version": "1.2", "configuration": 3}',
    '{"format_version": "1.2", "configuration": {}, "resource_changes": [3]}',
    '{"format_version": "1.2", "configuration": {}, "resource_changes": [{"address": "a"}]}',
    ('{"format_version": "1.2", "configuration": {"root_module": 4}, "resource_changes": [{"address": "a.b", '
     '"type": "a", "name": "b", "change": {"actions": ["create"], "after": {}}}]}'),
    "[" * 200000,
])
def test_wrong_files_get_a_sentence_not_a_crash(text):
    answer = client.post("/api/analyse", json={"files": {"a.json": text}})
    assert answer.status_code == 422 and isinstance(answer.json()["detail"], str)


def test_too_much_is_refused():
    assert client.post("/api/analyse", content=b"x" * 6_000_001).status_code == 413


def test_terraform_is_not_promised_for_own_plans():
    post("/api/replan", status=409, files=sample_files())


def test_nothing_left_to_plan_is_said():
    done = rounds(decisions(RIGHT, pin=True), 3)["replanned"]
    post("/api/replan", status=409, decisions=decisions(RIGHT, pin=True), replanned=done)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Terraform module bump desk" in client.get("/").text
