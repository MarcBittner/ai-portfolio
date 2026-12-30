import json

import pytest
from fastapi.testclient import TestClient

from platreview.api import app
from platreview.cli import main
from platreview.review import review
from platreview.samples import plan_for

client = TestClient(app)


def titles(result):
    return {f["id"].split(":")[0] for f in result["findings"]}


def test_new_service_is_blocked_for_each_mistake_in_it():
    result = client.post("/api/review", json={"plan": plan_for("assistant")}).json()
    assert result["verdict"] == "blocked"
    assert titles(result) == {"world", "wide", "one_task", "no_alarm", "retention"}


def test_applying_every_fix_lets_it_merge_and_shows_the_price():
    first = review(plan_for("assistant"))
    fixed = review(plan_for("assistant"), [f["id"] for f in first["findings"]])
    assert fixed["verdict"] == "can merge"
    assert fixed["cost_after"] > first["cost_after"]


def test_database_change_is_blocked_for_the_table_replacement():
    result = review(plan_for("cheaper"))
    assert result["verdict"] == "blocked"
    assert titles(result) == {"destroy", "protect", "single_az"}
    assert result["cost_after"] < result["cost_before"]


def test_routine_change_merges():
    assert review(plan_for("routine"))["verdict"] == "can merge"


def test_web_port_open_to_the_internet_is_allowed():
    change = {"actions": ["create"], "before": None, "after": {"ingress": [{"from_port": 443, "cidr_blocks": ["0.0.0.0/0"]}]}}
    plan = {"resource_changes": [{"address": "aws_security_group.lb", "type": "aws_security_group", "change": change}]}
    assert review(plan)["findings"] == []


@pytest.mark.parametrize("body,field", [({"plan": {}}, "plan.resource_changes"), ({"plan": {"resource_changes": [{}]}}, "resource_changes[0]"), ({}, "plan")])
def test_wrong_input_names_the_field(body, field):
    response = client.post("/api/review", json=body)
    assert response.status_code == 422
    assert field in response.json()["detail"]


def test_oversize_body_is_refused():
    assert client.post("/api/review", content=b"x" * 500_000, headers={"Content-Type": "application/json"}).status_code == 413


def test_odd_values_do_not_crash():
    change = {"actions": ["create"], "before": None, "after": {"policy": "not json", "ingress": "x", "desired_count": "many"}}
    plan = {"resource_changes": [{"address": f"{t}.x", "type": t, "change": change} for t in ("aws_security_group", "aws_iam_policy", "aws_ecs_service")]}
    assert client.post("/api/review", json={"plan": plan}).status_code == 200


def test_pipeline_exit_code_stops_a_blocked_change(tmp_path):
    for key, code in (("assistant", 1), ("routine", 0)):
        path = tmp_path / f"{key}.json"
        path.write_text(json.dumps(plan_for(key)))
        assert main([str(path)]) == code
    assert main([str(tmp_path / "missing.json")]) == 2


def test_page_and_samples_answer():
    assert "Guided tour" in client.get("/").text
    assert len(client.get("/api/samples").json()) == 3
