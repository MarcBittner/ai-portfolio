import pytest
from fastapi.testclient import TestClient

from rolloutsched import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)
