import pytest
from fastapi.testclient import TestClient

from docreview import llm
from docreview.api import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(app)


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "AI document review rubric" in client.get("/").text


def test_case_review_matches_label(client):
    c = client.get("/api/cases/mig-08").json()
    assert "count_mismatch" in c["defects"]
    assert any(f["check"] == "count_mismatch" for f in c["review"]["findings"])


def test_review_own_text_and_validation(client):
    body = {"text": "# Runbook: x\n## Overview\nThis runbook has three steps for restoring x.\n## Steps\n1. a\n2. b\n",
            "doc_type": "runbook"}
    r = client.post("/api/review", json=body).json()
    assert any(f["check"] == "count_mismatch" for f in r["findings"])
    assert client.post("/api/review", json={**body, "doc_type": "poem"}).status_code == 422
    assert client.post("/api/review", json={**body, "candidate": "nope"}).status_code == 404


def test_run_gate_and_cluster_persistence(client):
    d = client.post("/api/run?candidate=rubric-v3-fast").json()
    assert not d["gate"]["passed"]
    key = d["clusters"][0]["key"]
    before = len(client.get("/api/cases").json())
    added = client.post(f"/api/clusters/{key}/add?candidate=rubric-v3-fast").json()
    assert added["id"].startswith("reg-")
    assert client.post(f"/api/clusters/{key}/add?candidate=rubric-v3-fast").status_code == 409
    cases = client.get("/api/cases").json()
    assert len(cases) == before + 1
    again = client.post("/api/run?candidate=rubric-v3-fast").json()
    assert next(c for c in again["clusters"] if c["key"] == key)["added"]
    assert again["report"]["overall"]["n"] == before + 1


def test_feedback_without_gateway_is_labelled_template(client):
    body = {"text": "# Design: x\n## Goals\n- Target p99 latency: 200ms at 5 requests per second.\n"
                    "## Capacity\nThe load test budget for p99 latency is 350ms.\n", "doc_type": "design_doc"}
    f = client.post("/api/feedback", json=body).json()
    assert f["source"] == "template" and "No gateway" in f["note"]


def _answer(text):
    return {"choices": [{"message": {"content": text}}], "x_tier": "fallback", "x_label": "small model"}


FINDINGS = [{"id": "F1", "dimension": "accuracy", "severity": "major", "message": "m", "fix": "f"}]


def test_model_answer_with_real_ids_is_used(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_call", lambda p, v: _answer("Fix the count [F1]."))
    out = llm.feedback(FINDINGS)
    assert out["source"] == "model" and out["tier"] == "fallback"


@pytest.mark.parametrize("answer", ["Looks fine overall.", "See [F9]."])
def test_model_answer_with_missing_or_invented_ids_is_rejected(monkeypatch, answer):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_call", lambda p, v: _answer(answer))
    out = llm.feedback(FINDINGS)
    assert out["source"] == "template" and out["rejected"] and out["tier"] == "fallback"


def test_gateway_failure_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(p, v):
        raise TimeoutError

    monkeypatch.setattr(llm, "_call", boom)
    assert "unreachable" in llm.feedback(FINDINGS)["note"]
