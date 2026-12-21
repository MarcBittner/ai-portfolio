import pytest
from fastapi.testclient import TestClient

from spend.api import app, store


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    store.reset()


@pytest.fixture
def client():
    return TestClient(app)


def auth(client, role):
    return {"authorization": "Bearer " + client.post("/auth/token", json={"role": role}).json()["token"]}
