import pytest
from fastapi.testclient import TestClient

from board_gov import api
from board_gov.store import Store


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def store():
    return Store()


@pytest.fixture
def client():
    api._worlds.clear()
    api._cache.clear()
    return TestClient(api.app)
