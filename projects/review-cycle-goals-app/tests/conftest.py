import pytest
from fastapi.testclient import TestClient

from reviewcycle import service, store
from reviewcycle.api import app


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("MONGO_URL", raising=False)
    store.reset_client()
    service.reset()
    return TestClient(app)


def as_(user):
    return {"X-User": user}
