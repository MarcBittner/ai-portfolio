import pytest
from fastapi.testclient import TestClient

from t3review.api import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
