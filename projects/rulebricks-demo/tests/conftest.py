import uuid

import pytest
from fastapi.testclient import TestClient

from rulebricks_demo.api import app


@pytest.fixture
def client():
    c = TestClient(app)
    c.headers["x-session"] = uuid.uuid4().hex
    return c
