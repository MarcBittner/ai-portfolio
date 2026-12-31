import pytest
from fastapi.testclient import TestClient

from wipecheck.app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "work")


@pytest.fixture
def client(app):
    return TestClient(app)


def clean(client, server, read_back=True):
    state = client.post("/api/run", json={"server": server, "read_back": read_back}).json()
    while not state["run"]["done"]:
        state = client.post("/api/run/step").json()
    return state
