import pytest
from fastapi.testclient import TestClient

from feedlab.api import app


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
