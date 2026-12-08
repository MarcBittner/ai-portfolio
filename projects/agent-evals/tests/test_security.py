import json

import pytest
from fastapi.testclient import TestClient

from agent_evals import llm
from agent_evals.api import app
from agent_evals.bench import Config, run_config

client = TestClient(app)

_SECRETS = {
    "ANTHROPIC_API_KEY": "sk-ant-LEAKCANARY0001",
    "OPENROUTER_API_KEY": "sk-or-LEAKCANARY0003",
}


@pytest.fixture(autouse=True)
def hermetic(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "offline")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:1")
    for k, v in _SECRETS.items():
        monkeypatch.setenv(k, v)


def _clean(text: str):
    for v in _SECRETS.values():
        assert v not in text
    for pat in ("Traceback", 'File "'):
        assert pat not in text


def test_no_secret_in_any_get():
    for path in ("/health", "/providers", "/suite", "/findings", "/default-configs"):
        _clean(client.get(path).text)


def test_providers_reports_booleans_not_keys(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "auto")
    body = client.get("/providers").json()
    _clean(json.dumps(body))
    assert all(isinstance(v, bool) for v in body["available"].values())


_BAD_RUN = [
    {"config": {"planner": "evil"}},
    {"config": {"max_steps": 0}},
    {"config": {"max_steps": 500}},
    {"config": {"descriptions": "../../etc/passwd"}},
    {"k": 0}, {"k": 11}, {"seed": -1}, {"provider": "attacker"},
    {"task_ids": ["nope"]},
    {"task_ids": ["t01"] * 31},
]


@pytest.mark.parametrize("body", _BAD_RUN)
def test_run_rejects_bad_input_with_clean_422(body):
    r = client.post("/run", json=body)
    assert r.status_code == 422
    _clean(r.text)


def test_compare_rejects_oversize_and_duplicates():
    many = [{"planner": "rule", "max_steps": 4, "descriptions": "rich"}] * 25
    assert client.post("/compare", json={"configs": many}).status_code == 422
    dup = [{"planner": "rule"}, {"planner": "rule"}]
    r = client.post("/compare", json={"configs": dup})
    assert r.status_code == 422 and "duplicate" in r.text


def test_hostile_task_text_cannot_reach_a_tool_as_code():
    r = client.post("/run", json={"task_ids": ["t01"], "k": 1})
    assert r.status_code == 200
    body = json.dumps(r.json())
    assert "__import__" not in body


def test_unknown_route_and_debug_off():
    assert client.get("/debug").status_code == 404
    assert app.debug is False


def test_use_llm_offline_stays_offline_and_never_raises():
    r = client.post("/run", json={"config": {"planner": "llm"}, "use_llm": True,
                                  "provider": "offline", "k": 2, "detail": False})
    assert r.status_code == 200
    assert r.json()["planner_used"] == ["sim"]
    _clean(r.text)


def test_live_run_cap_enforced_when_a_provider_is_available(monkeypatch):
    monkeypatch.setattr(llm, "resolve_order", lambda p="auto": ["openrouter", "offline"])
    r = client.post("/run", json={"config": {"planner": "llm"}, "use_llm": True,
                                  "k": 5})
    assert r.status_code == 422 and "cap" in r.text


def test_real_model_failure_falls_back_to_sim(monkeypatch):
    monkeypatch.setattr(llm, "resolve_order", lambda p="auto": ["openrouter", "offline"])
    monkeypatch.setattr(llm, "complete", lambda *a, **k: llm.LLMResult(
        "", "offline", "none", ["openrouter: HTTPError"]))
    r = run_config(Config("llm", 4, "rich"), k=1, task_ids=["t01"], use_llm=True)
    assert r["planner_used"] == ["sim"]
    assert r["fallbacks"] == [] or isinstance(r["fallbacks"], list)


def test_hostile_model_output_is_counted_as_a_failed_call(monkeypatch):
    monkeypatch.setattr(llm, "resolve_order", lambda p="auto": ["openrouter", "offline"])
    seq = iter(['{"tool": "calculator", "args": {"expression": "__import__(1)"}}',
                'not json at all',
                '{"final": "OPENROUTER_API_KEY=leak"}'])
    monkeypatch.setattr(llm, "complete", lambda *a, **k: llm.LLMResult(
        next(seq), "openrouter", "m"))
    r = run_config(Config("llm", 4, "rich"), k=1, task_ids=["t01"], use_llm=True,
                   detail=True)
    steps = r["per_task"][0]["trajectory"]["steps"]
    assert [s["ok"] for s in steps] == [False, False]
    assert r["per_task"][0]["successes"] == 0
    assert r["planner_used"] == ["llm"]
