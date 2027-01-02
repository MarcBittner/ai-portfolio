import os
import tempfile

import pytest

os.environ["DATA_DIR"] = tempfile.mkdtemp() + "/visits"


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from duedates.api import app

    return TestClient(app)


@pytest.fixture
def case(client):
    """A signed-in visit with the dates already found."""
    mid = client.get("/api/session").json()["matter_id"]
    return f"/api/matters/{mid}", client.post(f"/api/matters/{mid}/read").json()
