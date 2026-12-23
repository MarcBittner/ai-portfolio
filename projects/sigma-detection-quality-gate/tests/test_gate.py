from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from detgate import engine, gate
from detgate.api import app

CONTENT = Path(__file__).resolve().parents[1] / "content"
SHIPPED = sorted((CONTENT / "detections").glob("*.yml"))
client = TestClient(app)


def read(name, folder="detections"):
    return (CONTENT / folder / name).read_text()


def draft():
    return read("office-encoded-powershell.yml", "review")


def tuned():
    return draft().replace("  condition: selection\n", "  filter_deploy_tool:\n"
                           "    process.parent.name: deploytool.exe\n"
                           "  condition: selection and not filter_deploy_tool\n")


@pytest.mark.parametrize("path", SHIPPED, ids=lambda p: p.stem)
def test_every_shipped_detection_passes_the_gate(path):
    report = gate.evaluate(path.read_text())
    assert report["ships"], [c for c in report["checks"] if not c["passed"]]
    assert report["attack_alerts"] == 1


def test_imported_rules_are_refused():
    failed = {}
    for path in (CONTENT / "imported").glob("*.yml"):
        report = gate.evaluate(path.read_text())
        assert not report["ships"]
        failed[path.stem] = {c["name"] for c in report["checks"] if not c["passed"]}
    assert "Normalized fields only" in failed["community-suspicious-powershell"]
    assert failed["community-any-failed-logon"] == {"Quiet on the baseline week"}


def test_draft_is_blocked_until_the_deploy_tool_is_filtered():
    report = gate.evaluate(draft())
    assert (report["false_positives"], report["ships"]) == (2, False)
    report = gate.evaluate(tuned())
    assert (report["false_positives"], report["attack_alerts"], report["ships"]) == (0, 1, True)


def test_parser_rename_blinds_a_passing_rule():
    report = gate.evaluate(tuned(), drift=True)
    assert report["attack_alerts"] == 0
    assert not report["ships"]


def test_correlation_needs_order_and_window():
    rule = engine.load_rule(read("05-agent-reads-secret-then-calls-out.yml"))
    base = {"event.category": "ai_agent", "host.name": "r1"}
    fetch = {**base, "event.action": "http_request", "url.domain": "x.example", "id": "1"}
    secret = {**base, "event.action": "file_read", "file.path": "/a/.env", "id": "2"}

    def at(event, minute):
        return {**event, "@timestamp": f"2026-03-09T10:{minute:02d}:00Z"}

    assert engine.run(rule, [at(secret, 0), at(fetch, 4)])
    assert not engine.run(rule, [at(secret, 0), at(fetch, 9)])
    assert not engine.run(rule, [at(fetch, 0), at(secret, 4)])


def test_lucene_query():
    query = gate.evaluate(read("04-lsass-memory-access.yml"))["lucene"]
    assert query == ("(event.action:access AND target.process.name:lsass.exe) AND NOT "
                     "(process.name:edr\\-sensor.exe)")


@pytest.mark.parametrize("bad", ["a: &a 1\nb: *a", "detection: 3", ":::", "title: x",
                                 "detection:\n  selection: {a|re: x}",
                                 "detection:\n  selection: {event.action: a}\n  condition: nothing",
                                 "detection:\n  selection: {event.action: a}\ncorrelation: 3",
                                 "detection:\n  selection: {event.action: a}\ntests: [3]"])
def test_bad_rules_are_a_clear_422(bad):
    response = client.post("/api/evaluate", json={"rule": bad})
    assert response.status_code == 422, response.text
    assert response.json()["detail"]


def test_api_content_and_page():
    body = client.get("/api/content").json()
    assert len(body["rules"]) == 7
    assert next(i["technique"] for i in body["backlog"] if not i["covered_by"]) == "T1059.001"
    assert client.get("/health").json() == {"status": "ok"}
    assert "Detection quality gate" in client.get("/").text
