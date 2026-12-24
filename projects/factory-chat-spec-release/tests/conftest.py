import pytest
from fastapi.testclient import TestClient

from specdesk import main
from specdesk.erp import Erp


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setattr(main, "erp", Erp())
    return TestClient(main.app)


@pytest.fixture
def items(client):
    return {i["sku"]: i for i in client.get("/api/sample").json()["items"]}
