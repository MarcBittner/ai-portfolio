import pytest
from fastapi.testclient import TestClient

from cad_agent import api
from cad_agent.auth import DEMO_TOKENS


@pytest.fixture(scope="session")
def client():
    return TestClient(api.app)


@pytest.fixture(scope="session")
def svc():
    return api.svc


AGENT = {"authorization": "Bearer demo-agent"}
VIEWER = {"authorization": "Bearer demo-viewer"}
__all__ = ["DEMO_TOKENS"]
