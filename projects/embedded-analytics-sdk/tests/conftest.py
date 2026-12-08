import pytest
from fastapi.testclient import TestClient

from embedded_analytics import auth
from embedded_analytics.api import app


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def hdr():
    return lambda tenant: {"authorization": "Bearer " + auth.mint(tenant)}
