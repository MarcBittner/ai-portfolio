import json

import httpx
import pytest

from connectorproof import engine, propose
from connectorproof.engine import BadInput

from .conftest import row, small


def model(monkeypatch, answer=None, error=None, status=200):
    sent = []

    def post(url, json, headers, timeout):
        sent.append((url, json, headers))
        if error:
            raise error
        request = httpx.Request("POST", url)
        return httpx.Response(status, json={"choices": [{"message": {"content": answer}}]}, request=request)

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test/v1/")
    monkeypatch.setattr(propose.httpx, "post", post)
    return sent


def test_rules_read_the_sample(docs):
    p = propose.propose(docs[0])
    assert p["by"] == "rules"
    assert p["spec"]["fields"] == {
        "title": "check.headline", "rule": "check.id", "asset": "repo", "severity": "grade", "path": "file", "line": "line", "detail": "evidence",
    }
    assert p["spec"]["coverage"] == {"at": "scan.targets", "name": "repo", "status": "state", "done": ["complete"]}
    assert p["spec"]["severity_map"] == {"P1": "critical", "P2": "high", "P3": "medium", "P4": "low"}


def test_rules_read_sarif():
    result = {"ruleId": "X1", "level": "error", "message": {"text": "bad"}, "locations": [{"physicalLocation": {"artifactLocation": {"uri": "a.py"}, "region": {"startLine": 3}}}]}
    spec = propose.by_rules({"version": "2.1.0", "runs": [{"tool": {"driver": {"rules": [{"id": "X1"}]}}, "results": [result]}]})
    assert spec["findings_at"] == "runs.0.results"
    assert spec["fields"]["rule"] == "ruleId"
    assert spec["fields"]["path"].endswith("artifactLocation.uri")
    assert spec["severity_map"] == {"error": "high"}


def test_no_findings_is_said():
    with pytest.raises(BadInput, match="no list of findings"):
        propose.propose({"a": 1})


def test_the_model_sees_no_content(monkeypatch, docs):
    sent = model(monkeypatch, "{}")
    propose.propose(docs[0])
    text = json.dumps(sent[0][1])
    for secret in ("AKIAIOSFODNN7EXAMPLE", "Tr4ining", "billing-api", "src/", "SELECT", "payments", "SQL-014"):
        assert secret not in text
    assert '\\"P1\\"' in text


def test_severity_values_are_held_back_when_they_look_like_content():
    doc = small([row(sev="a sentence that is far too long")])
    assert propose.outline(doc, propose.by_rules(doc))["severity_values"] == []


def test_only_what_exists_is_taken_from_the_model(monkeypatch, docs):
    model(monkeypatch, "Sure: " + json.dumps({
        "fields": {"path": "file", "title": "invented", "nonsense": "x"}, "severity_map": {"P1": "high", "P9": "low", "P2": "awful"},
        "key": ["check.id", "function", "ghost"], "reason": "because",
    }))
    p = propose.propose(docs[0])
    assert p["by"] == "model"
    assert p["spec"]["fields"]["title"] == "check.headline"
    assert p["spec"]["severity_map"]["P1"] == "high" and p["spec"]["severity_map"]["P2"] == "high"
    assert p["spec"]["key"] == ["check.id", "repo", "file", "line"]
    assert len(p["refused"]) == 4


@pytest.mark.parametrize("bad", [
    {"error": httpx.ConnectError("down")}, {"error": httpx.ReadTimeout("slow")}, {"answer": "no idea"}, {"answer": "[1]"}, {"answer": "{broken"},
    {"answer": None}, {"answer": "{}", "status": 500},
])
def test_a_failing_model_leaves_the_rules(monkeypatch, docs, bad):
    model(monkeypatch, **bad)
    p = propose.propose(docs[0])
    assert p["by"] == "rules"
    assert "did not give a usable answer" in p["note"]
    assert engine.check_spec(p["spec"])


def test_model_calls_are_capped(monkeypatch, docs):
    sent = model(monkeypatch, "{}")
    monkeypatch.setattr(propose, "budget", propose.Budget(1))
    assert propose.propose(docs[0])["by"] == "model"
    assert "used up" in propose.propose(docs[0])["note"]
    assert len(sent) == 1


def test_the_key_goes_in_the_header_only_when_set(monkeypatch, docs):
    sent = model(monkeypatch, "{}")
    propose.propose(docs[0])
    monkeypatch.setenv("LLM_API_KEY", "k")
    propose.propose(docs[0])
    assert [s[2] for s in sent] == [{}, {"Authorization": "Bearer k"}]


def test_the_key_of_the_model_is_offered_and_not_put_in_use(monkeypatch, docs):
    """The page opens on the same first guess with and without a model."""
    by_rules = propose.propose(docs[0])
    assert by_rules["model_key"] is None
    key = ["check.id", "repo", "function", "evidence"]
    model(monkeypatch, json.dumps({"key": key}))
    p = propose.propose(docs[0])
    assert (p["model_key"], p["spec"]["key"]) == (key, by_rules["spec"]["key"])
    model(monkeypatch, json.dumps({"key": ["ghost"]}))
    assert propose.propose(docs[0])["model_key"] is None
