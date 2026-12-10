import pytest
from fastapi.testclient import TestClient

from alert_desk.api import app, calls


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    calls.clear()


@pytest.fixture
def client():
    return TestClient(app)
