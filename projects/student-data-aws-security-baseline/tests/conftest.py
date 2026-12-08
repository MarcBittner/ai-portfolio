import pytest
from fastapi.testclient import TestClient

from sdbase import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.LEDGER.sessions.clear()
    return TestClient(api.app)
