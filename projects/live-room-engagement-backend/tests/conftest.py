import os

import pytest
from fastapi.testclient import TestClient

from lreb.api import build_app
from lreb.store import MemStore, PgStore


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def stores():
    out = [MemStore]
    if os.environ.get("TEST_DATABASE_URL"):
        out.append(lambda: PgStore(os.environ["TEST_DATABASE_URL"]))
    return out


@pytest.fixture(params=stores())
def store(request):
    s = request.param()
    s.reset()
    return s


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(store, clock):
    with TestClient(build_app(store, clock)) as c:
        yield c
