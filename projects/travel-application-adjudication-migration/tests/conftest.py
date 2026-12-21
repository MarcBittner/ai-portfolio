import pytest
from django.test import Client

from travel_adjudication import legacy


@pytest.fixture
def client(db):
    legacy.seed()
    return Client()


@pytest.fixture
def synced(client):
    assert client.post("/api/ops/sync").status_code == 200
    return client
