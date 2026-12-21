import pytest
from fastapi.testclient import TestClient

from fallbackgate import api


@pytest.fixture
def client():
    return TestClient(api.app)
