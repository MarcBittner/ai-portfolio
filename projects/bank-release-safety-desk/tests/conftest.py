import pytest
from fastapi.testclient import TestClient

from releasegate import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.store._items.clear()
    return TestClient(api.app)
