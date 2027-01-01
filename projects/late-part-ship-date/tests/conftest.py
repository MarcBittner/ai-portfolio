import pytest
from fastapi.testclient import TestClient

from lateship.app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(str(tmp_path / "shop.db"))


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        c.get("/api/state")
        yield c
