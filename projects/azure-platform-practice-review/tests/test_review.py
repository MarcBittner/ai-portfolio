import json

import pytest
from fastapi.testclient import TestClient

from platreview import sample
from platreview.__main__ import main
from platreview.api import app
from platreview.estate import InputError, parse_pipeline, parse_plan
from platreview.review import gate, review
from platreview.standards import STANDARDS

client = TestClient(app)


def ids(rows):
    return {r["id"] for r in rows}


def test_each_sample_change_gets_the_expected_verdict():
    risky = gate("plan", sample.SAMPLES["risky-plan"]["text"], {})
    assert risky["blocked"]
    assert ids(risky["blocking"]) == {"SEC-1", "NET-3"}
    assert ids(risky["warnings"]) == {"COST-1"}
    assert ids(gate("pipeline", sample.DIRECT_PIPELINE, {})["blocking"]) == {"DEL-1", "DEL-2"}
    for name in ("clean-plan", "clean-pipeline"):
        s = sample.SAMPLES[name]
        result = gate(s["kind"], s["text"], {})
        assert not result["blocked"] and not result["warnings"] and result["checked"] > 0


def test_every_standard_is_missed_somewhere_in_the_sample_estate():
    result = review(sample.TEAMS, {}, 15)
    missed = {r["id"] for t in result["teams"] for r in t["rows"] if r["gaps"]}
    assert missed == {s.id for s in STANDARDS}
    assert next(t for t in result["teams"] if t["name"] == "Customer portal")["score"] == 100


def test_advisory_warns_without_blocking_and_off_is_not_checked():
    text = sample.SAMPLES["risky-plan"]["text"]
    advisory = gate("plan", text, {"SEC-1": "advisory", "NET-3": "off"})
    assert not advisory["blocked"]
    assert "SEC-1" in ids(advisory["warnings"])
    assert "NET-3" not in ids(advisory["warnings"])


def test_plan_orders_critical_first_and_respects_capacity():
    result = review(sample.TEAMS, {}, 10)
    phases = result["plan"]["phases"]
    assert phases[0]["items"][0]["severity"] == "critical"
    assert all(p["days"] <= 10 for p in phases)
    assert result["score"] < phases[0]["score_after"] <= phases[1]["score_after"] <= phases[2]["score_after"]
    scheduled = sum(len(p["items"]) for p in phases) + len(result["plan"]["later"])
    assert scheduled == sum(1 for t in result["teams"] for r in t["rows"] if r["gaps"])
    assert review(sample.TEAMS, {}, 200)["plan"]["phases"][0]["score_after"] == 100


def test_child_modules_are_read():
    child = {"resources": [sample.res("azurerm_key_vault", "x", purge_protection_enabled=False)]}
    doc = json.dumps({"planned_values": {"root_module": {"child_modules": [child]}}})
    assert ids(gate("plan", doc, {})["warnings"]) == {"SEC-2", "COST-1"}


@pytest.mark.parametrize("text", ["nope", "[]", "{}", '{"planned_values": {"root_module": {}}}', "[" * 100000])
def test_bad_plans_are_refused(text):
    with pytest.raises(InputError):
        parse_plan(text)


@pytest.mark.parametrize("text", ["a: [", "just words", "name: x"])
def test_bad_pipelines_are_refused(text):
    with pytest.raises(InputError):
        parse_pipeline(text)


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Azure platform practice review" in client.get("/").text
    assert client.post("/api/review", json={}).json()["critical"] > 0
    assert client.post("/api/check", json={"kind": "plan", "text": "x"}).status_code == 422
    assert client.post("/api/review", json={"days_per_month": 0}).status_code == 422


def test_command_line_exit_codes(tmp_path, capsys):
    risky, clean = tmp_path / "azure-pipelines.yml", tmp_path / "plan.json"
    risky.write_text(sample.DIRECT_PIPELINE)
    clean.write_text(sample.SAMPLES["clean-plan"]["text"])
    assert main(["check", str(clean)]) == 0
    assert main(["check", str(risky), str(clean)]) == 1
    assert "##vso[task.logissue type=error]DEL-1" in capsys.readouterr().out
    assert main(["check", str(tmp_path / "missing.json")]) == 2
