import pytest
from fastapi.testclient import TestClient

from claimworker import reader, store


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    reader.CACHE.clear()
    store.reset()
    from claimworker.api import app

    return TestClient(app)
