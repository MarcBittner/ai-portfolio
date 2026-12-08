import pytest
from fastapi.testclient import TestClient

from osv import api, evaluate, s3store


@pytest.fixture(scope="session")
def endpoint():
    srv, url = evaluate.serve()
    yield url
    srv.should_exit = True


@pytest.fixture
def client(monkeypatch, endpoint):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.setenv("S3_VALIDATE_ENDPOINT", endpoint)
    s3store.reset()
    return TestClient(api.app)
