import pytest
from fastapi.testclient import TestClient

from freightgate.api import app


@pytest.fixture
def client():
    return TestClient(app)
