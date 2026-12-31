import pytest
from fastapi.testclient import TestClient

from agenthandover.app import create_app


@pytest.fixture(scope="session")
def app():
    application = create_app()
    with TestClient(application):
        yield application


@pytest.fixture
def client(app):
    return TestClient(app)
