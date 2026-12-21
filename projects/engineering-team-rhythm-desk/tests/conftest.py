import pytest
from fastapi.testclient import TestClient

from rhythm.api import app


@pytest.fixture
def client():
    c = TestClient(app)
    for t in ("informal", "steady", "overloaded"):
        c.post(f"/api/teams/{t}/reset")
    return c
