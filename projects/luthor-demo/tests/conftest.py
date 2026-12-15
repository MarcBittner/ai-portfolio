import pytest
from fastapi.testclient import TestClient

from luthordesk.api import app
from luthordesk.desk import desk


@pytest.fixture(autouse=True)
def fresh():
    desk.reset()
    yield
    desk.reset()


@pytest.fixture
def client():
    return TestClient(app)


def who(name="Dana Okoye", role="compliance"):
    return {"reviewer": name, "role": role}
