import pytest
from fastapi.testclient import TestClient

from viewerlab import api
from viewerlab.chat import ChatRoom


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def room(clock):
    return ChatRoom(clock)


@pytest.fixture
def client(clock):
    api.app.state.room = ChatRoom(clock)
    return TestClient(api.app)
