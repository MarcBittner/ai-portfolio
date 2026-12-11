import pytest
from fastapi.testclient import TestClient

from dataroom import api, corpus
from dataroom.harness import Session
from dataroom.ingest import ingest


@pytest.fixture(scope="session")
def files():
    return corpus.dataroom()


@pytest.fixture(scope="session")
def room(files):
    return ingest(files)


@pytest.fixture(scope="session")
def session(files):
    return Session(files)


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)
