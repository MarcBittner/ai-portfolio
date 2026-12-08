import pytest
from fastapi.testclient import TestClient

from poc_kit.api import create_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(create_app(str(tmp_path / "t.db")))
