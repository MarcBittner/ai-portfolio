import pytest
from fastapi.testclient import TestClient

from eligibility_lab import api, llmclf, store


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    llmclf.CALIBRATION.state = {"status": "idle"}
    api._HITS.clear()


@pytest.fixture
def client():
    return TestClient(api.app)
