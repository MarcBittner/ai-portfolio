import pytest
from fastapi.testclient import TestClient

from actp import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api._EVAL.clear()
    return TestClient(api.app)
