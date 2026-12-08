import pytest
from fastapi.testclient import TestClient

from recoveryagent import llm
from recoveryagent.api import create_app
from recoveryagent.store import Store


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def store():
    return Store()


@pytest.fixture
def client(store):
    return TestClient(create_app(store))


@pytest.fixture
def fake_model(monkeypatch):
    state = {"reply": "", "tier": "fallback"}

    def complete(system, prompt, max_tokens=60, visitor="", timeout=None):
        return llm.LLMResult(state["reply"], state["tier"], "small CPU model", "qwen", 5)

    monkeypatch.setattr(llm, "complete", complete)
    return state
