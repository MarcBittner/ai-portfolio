import pytest
from fastapi.testclient import TestClient

from contentops import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.LAKES.clear()
    c = TestClient(api.app)
    c.headers["x-session"] = "test-session-1"
    return c
