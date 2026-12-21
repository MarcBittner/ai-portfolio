import pytest
from fastapi.testclient import TestClient

from opsbench.api import create_app


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def client():
    return TestClient(create_app())
