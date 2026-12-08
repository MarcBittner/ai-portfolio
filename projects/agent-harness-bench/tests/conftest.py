import os

import pytest
from fastapi.testclient import TestClient

os.environ["HARNESS_STEP_DELAY"] = "0"

from agent_harness import policy  # noqa: E402
from agent_harness.api import build  # noqa: E402
from agent_harness.runtime import Engine  # noqa: E402
from agent_harness.store import Store  # noqa: E402


@pytest.fixture
def engine(tmp_path):
    return Engine(Store(str(tmp_path / "t.db")))


@pytest.fixture
def v1():
    return policy.versions()["v1"]


@pytest.fixture
def client(tmp_path):
    return TestClient(build(str(tmp_path / "api.db")))
