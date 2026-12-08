import pytest
from fastapi.testclient import TestClient

from dmemo import api
from dmemo.corpus import bundle_demo
from dmemo.index import Index
from dmemo.store import Store


@pytest.fixture(scope="session")
def index():
    return Index(bundle_demo())


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.store = Store()
    api._claims.clear()
    return TestClient(api.app)
