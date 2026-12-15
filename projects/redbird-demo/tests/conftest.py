import pytest
from fastapi.testclient import TestClient

from redbird_demo.api import app


@pytest.fixture()
def client():
    return TestClient(app)
