import pytest
from fastapi.testclient import TestClient

from suitresponse import llm
from suitresponse.api import create_app
from suitresponse.cases import GUIDED
from suitresponse.store import Store


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def client():
    return TestClient(create_app(Store(":memory:")))


@pytest.fixture
def clean():
    return GUIDED["clean"]["text"]


@pytest.fixture
def messy():
    return GUIDED["messy"]["text"]


@pytest.fixture
def fake_model(monkeypatch):
    """Replace the gateway call with a scripted reply."""
    state = {"reply": "", "tier": "fallback"}

    def complete(system, prompt, max_tokens=60, visitor="", timeout=None):
        return llm.LLMResult(state["reply"], state["tier"], "small CPU model", "qwen", 5)

    monkeypatch.setattr(llm, "complete", complete)
    return state
