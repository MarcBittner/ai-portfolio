import pytest
from fastapi.testclient import TestClient

from gpu_console import api


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.store.reset()
    api._eval_cache.clear()
    return TestClient(api.app)


def h(key="demo-admin-a"):
    return {"x-api-key": key}
