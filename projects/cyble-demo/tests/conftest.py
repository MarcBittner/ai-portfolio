import pytest
from fastapi.testclient import TestClient

from cyble_demo.api import app
from cyble_demo.service import store


@pytest.fixture()
def client():
    store.reset()
    yield TestClient(app)
    store.reset()
