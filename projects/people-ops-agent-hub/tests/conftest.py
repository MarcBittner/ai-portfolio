import pytest
from fastapi.testclient import TestClient

from peopleops import store
from peopleops.api import app


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    store.reset()


@pytest.fixture
def client():
    return TestClient(app)
