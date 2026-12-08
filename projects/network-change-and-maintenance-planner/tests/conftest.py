import pytest
from fastapi.testclient import TestClient

from netchange import actions, api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    actions.PROPOSALS.clear()
    actions.AUDIT.clear()
    return TestClient(api.app)
