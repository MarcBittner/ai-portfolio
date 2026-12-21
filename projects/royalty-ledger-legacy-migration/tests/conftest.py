import pytest
from django.test import Client

from royalty_ledger import legacy


@pytest.fixture
def client(db):
    legacy.seed()
    return Client()


@pytest.fixture
def synced(client):
    assert client.post("/api/ops/sync").status_code == 200
    return client


@pytest.fixture
def allocated(synced):
    assert synced.post("/api/ops/allocate").status_code == 200
    return synced
