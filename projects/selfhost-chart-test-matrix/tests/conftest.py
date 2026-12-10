import pytest
from fastapi.testclient import TestClient

from chartmatrix import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)
