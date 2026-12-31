import json

import pytest
import yaml
from fastapi.testclient import TestClient

from regate import __main__, core, pipeline
from regate.api import app

client = TestClient(app)
OK = {"finding": "SAST-1", "approver": "D. Hale", "reason": "Only signed-in dispatchers reach search", "days": 14}
DONE = {"SEC-1", "SCA-1"}


def ev(**kw):
    return core.evaluate("work-orders", kw.pop("env", "prod"), **kw)


def state(out, fid):
    return next(f for f in out["findings"] if f["id"] == fid)["state"]


def sarif(tool="Semgrep", level="error", **result):
    return json.dumps({"runs": [{"tool": {"driver": {"name": tool}}, "results": [{"ruleId": "x", "level": level, "message": {"text": "boom"}, **result}]}]})


def test_main_action_hold_then_fix_and_except_ships():
    assert ev()["decision"] == "HOLD"
    assert ev(fixed=DONE)["decision"] == "HOLD"
    out = ev(fixed=DONE, exceptions=[OK], today="2026-01-01")
    assert out["decision"] == "SHIP" and out["reasons"] == []
    assert "Approved by D. Hale for 14 days" in out["record"]


@pytest.mark.parametrize("change", [{"approver": ""}, {"approver": "r ortiz"}, {"reason": "too short"}, {"days": 31}, {"days": 0}])
def test_a_bad_exception_does_not_count(change):
    out = ev(fixed=DONE, exceptions=[{**OK, **change}])
    assert out["decision"] == "HOLD" and state(out, "SAST-1") == "blocks"


def test_a_secret_cannot_be_excepted():
    out = ev(fixed={"SCA-1"}, exceptions=[OK, {**OK, "finding": "SEC-1", "days": 1}])
    assert state(out, "SEC-1") == "blocks" and out["decision"] == "HOLD"


def test_an_old_exception_has_run_out():
    out = core.evaluate("outage-map", "prod")
    f = next(f for f in out["findings"] if f["id"] == "SCA-2")
    assert f["state"] == "blocks" and "ran out 15 days ago" in f["note"]


def test_production_needs_more_evidence_than_test():
    assert core.evaluate("outage-map", "test")["decision"] == "SHIP"
    reasons = core.evaluate("outage-map", "prod")["reasons"]
    assert "Missing evidence: Signed artifact" in reasons and "Missing evidence: Running-app scan (DAST)" in reasons


def test_pasted_report_adds_a_finding_that_holds():
    out = ev(fixed=DONE, exceptions=[OK], reports=[sarif()])
    assert out["decision"] == "HOLD" and state(out, "R1-1") == "blocks"
    assert state(ev(reports=[sarif("Gitleaks", "note")]), "R1-1") == "blocks"


def test_pasted_report_counts_as_missing_evidence_supplied():
    out = core.evaluate("network-baseline", "prod", fixed={"IAC-1"})
    assert out["decision"] == "SHIP"


@pytest.mark.parametrize("text", ["", "[]", "{}", "not json", '{"runs":[]}', '{"runs":[{}]}', '{"runs":[{"tool":{"driver":{"name":"a"}},"results":[5]}]}',
                                  sarif(properties={"security-severity": "high"}), "[" * 100000, "x" * 200_001])
def test_bad_report_is_refused_with_words(text):
    r = client.post("/api/evaluate", json={"release": "work-orders", "env": "prod", "reports": [text]})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


@pytest.mark.parametrize("kind", ["container", "web", "infra"])
@pytest.mark.parametrize("platform", ["azure", "github"])
def test_templates_are_yaml_with_the_gate(kind, platform):
    text = pipeline.render(kind, platform)
    assert yaml.safe_load(text) and "python -m regate" in text and "gitleaks" in text
    assert ("checkov" in text) == (kind == "infra")


def test_command_line_gate_exit_code(tmp_path):
    bad, ok = tmp_path / "a.sarif", tmp_path / "b.sarif"
    bad.write_text(sarif())
    ok.write_text(sarif(level="warning"))
    assert __main__.main(["prod", str(bad)]) == 1
    assert __main__.main(["test", str(bad)]) == 0
    assert __main__.main(["prod", str(ok)]) == 0
    assert __main__.main(["prod", str(tmp_path / "none")]) == 2


def test_pages_and_inputs():
    assert "Release evidence gate" in client.get("/").text
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/releases").json()) == 3
    assert client.get("/api/pipeline?release=nope").status_code == 404
    assert client.post("/api/evaluate", json={"release": "nope", "env": "prod"}).status_code == 422
