import pytest
from fastapi.testclient import TestClient

from rendergate import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.runs.clear()
    return TestClient(api.app)
