import pytest
from fastapi.testclient import TestClient

from exdelivery import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.LEDGER.sessions.clear()
    return TestClient(api.app)
