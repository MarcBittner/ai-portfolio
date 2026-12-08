import pytest
from fastapi.testclient import TestClient

from analysis_mcp import api


@pytest.fixture(scope="session")
def client():
    return TestClient(api.app)


@pytest.fixture(scope="session")
def svc():
    return api.svc


ANALYST = {"authorization": "Bearer demo-analyst"}
VIEWER = {"authorization": "Bearer demo-viewer"}
