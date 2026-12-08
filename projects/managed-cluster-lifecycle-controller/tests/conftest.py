import pytest
from fastapi.testclient import TestClient

from lifecycle import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.SESSIONS.clear()
    c = TestClient(api.app)
    c.headers.update({"x-session": "t1"})
    return c
