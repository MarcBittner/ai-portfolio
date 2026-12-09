import pytest
from fastapi.testclient import TestClient

from dbplatform import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.AUDIT.clear()
    return TestClient(api.app)
