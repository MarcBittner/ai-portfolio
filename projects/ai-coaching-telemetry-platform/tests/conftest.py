import pytest
from fastapi.testclient import TestClient

from coachtel import api


@pytest.fixture()
def client():
    api.plat.reset()
    return TestClient(api.app)


U1 = {"X-Demo-Role": "user", "X-Demo-User": "u01"}
U6 = {"X-Demo-Role": "user", "X-Demo-User": "u06"}
LEAD = {"X-Demo-Role": "leader"}
