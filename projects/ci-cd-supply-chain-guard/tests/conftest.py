import pytest
from fastapi.testclient import TestClient

from supplychain import api, changes


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    changes.BOARD.reset()
    return TestClient(api.app)
