import json
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from golive import compare, engine, report
from golive.app import app

client = TestClient(app)


def press(rule):
    response = client.post("/api/test", json={"rule": rule})
    assert response.status_code == 200
    return response.json()


def test_rego_tests_pass():
    done = subprocess.run([engine.opa(), "test", str(engine.POLICY)], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("rule", [1, 2, 3])
def test_every_service_gets_the_answer_written_by_hand(rule):
    got = {row["id"]: row["verdict"] for row in press(rule)["rows"]}
    assert got == {sid: expected for (sid, r), expected in engine.answers().items() if r == rule}


def test_first_line_counts_the_rows_and_moves_with_the_rule():
    sentences = set()
    for rule in engine.RULES:
        data = press(rule)
        verdicts = [row["verdict"] for row in data["rows"]]
        assert data["counts"] == {v: verdicts.count(v) for v in ("stopped", "unknown", "fine")}
        assert verdicts == sorted(verdicts, key=report.ORDER.get)
        assert f"stops {data['counts']['stopped']} of 16 releases" in data["sentence"]
        sentences.add(data["sentence"])
    assert len(sentences) == 3


def test_every_row_that_is_not_fine_has_a_planned_fix_that_passes():
    for rule in engine.RULES:
        for row in press(rule)["rows"]:
            detail = client.get(f"/api/row/{rule}/{row['id']}").json()
            if row["verdict"] == "fine":
                assert detail["fix"] is None and detail["note"] is None
                continue
            assert detail["fix"]["verdict"] == "fine", (rule, row["id"])
            assert detail["fix"]["files"] and detail["fix"]["lines"]
            assert detail["deciding"][0]["address"]
            assert detail["note"].startswith(f"Hi {row['team']} team")


def test_an_unknown_value_is_explained_from_the_plan_references():
    detail = client.get("/api/row/1/photo-upload").json()
    assert detail["verdict"] == "unknown"
    assert "aws_s3_bucket.files.arn" in detail["deciding"][0]["note"]


@pytest.mark.parametrize("broken", ["{", "[]", '{"format_version": "1.2"}', ""])
def test_a_plan_that_cannot_be_read_is_never_fine(tmp_path, broken):
    path = tmp_path / "plan.json"
    path.write_text(broken)
    for rule in engine.RULES:
        case = {**engine.services()[0], "plan": engine.read_plan(path)}
        result = engine.judge(rule, [case])[case["id"]]
        assert result["verdict"] == "unknown"
        assert "cannot be read" in result["findings"][0]["reason"]


def test_a_failing_rule_program_is_said_and_the_next_press_works(monkeypatch):
    monkeypatch.setenv("OPA", shutil.which("false"))
    response = client.post("/api/test", json={"rule": 1})
    assert response.status_code == 424
    monkeypatch.undo()
    assert press(1)["rows"]


def test_the_fix_changes_only_what_it_says():
    plan = engine.read_plan(engine.ROOT / "services" / "invoice-files" / "plan.json")
    assert compare.plan_lines(plan, plan) == []


def test_exam_plans_are_counted_from_a_run():
    exam = press(1)["check"]["exam"]
    assert exam["total"] == len(engine.exam())
    assert exam["right"] + exam["wrong"] + exam["left"] == exam["total"]


def test_routes_refuse_what_is_not_there():
    assert client.get("/health").status_code == 200
    assert client.post("/api/test", json={"rule": 4}).status_code == 422
    assert client.get("/api/row/1/no-such-service").status_code == 404
    assert client.get("/api/row/9/invoice-files").status_code == 404
    assert client.get("/api/row/1/..%2F..%2Fpolicy").status_code == 404


def test_whole_plans_stay_on_the_server():
    body = json.dumps([press(1), client.get("/api/row/1/invoice-files").json()])
    assert "resource_changes" not in body and "after_unknown" not in body


def test_note_names_every_line_and_change_the_team_needs():
    note = report.row(2, "support-attachments")["note"]
    for needed in ("backup_retention_period", "delete_automated_backups", "deletion_protection"):
        assert needed in note
