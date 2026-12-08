import pytest
from fastapi.testclient import TestClient

from rollout import api, data
from rollout import reqs as rq


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


@pytest.fixture(params=sorted(data.CUSTOMERS))
def cust(request):
    c = data.get(request.param)
    return c, rq.parse(c["requirements"])
