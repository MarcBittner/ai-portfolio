import pytest
from fastapi.testclient import TestClient

from teammove.main import app


@pytest.fixture(scope="session")
def server():
    with TestClient(app) as running:
        yield running


@pytest.fixture
def visitor(server):
    server.cookies.clear()
    server.post("/api/reset")
    return server
