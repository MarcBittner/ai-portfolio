import pytest
from fastapi.testclient import TestClient

from pocketsuite_demo.api import app, engine


@pytest.fixture()
def client():
    c = TestClient(app)
    c.post("/api/reset")
    return c


@pytest.fixture()
def eng(client):
    return engine


def journal_count():
    return engine.row("SELECT COUNT(*) n FROM journal")["n"]


def legs(ref, leg):
    return engine.row("SELECT COUNT(*) n FROM journal WHERE ref=? AND leg=?", ref, leg)["n"]
