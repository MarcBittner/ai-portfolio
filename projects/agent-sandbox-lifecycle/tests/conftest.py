import pytest
from fastapi.testclient import TestClient

from sandbox_lifecycle import api


@pytest.fixture(scope="session")
def orch():
    return api.orch


@pytest.fixture(scope="session")
def client():
    return TestClient(api.app)
