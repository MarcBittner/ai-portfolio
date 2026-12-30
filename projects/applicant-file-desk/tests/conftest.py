import pytest
from fastapi.testclient import TestClient

from filedesk.api import app


@pytest.fixture
def client():
    return TestClient(app)
