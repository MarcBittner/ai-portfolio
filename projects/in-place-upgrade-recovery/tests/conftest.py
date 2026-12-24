import os

import pytest

os.environ["UPGRADER_BATCH_PAUSE"] = "0"
os.environ["UPGRADER_SCALE"] = "0.1"

from upgrader import db, runner, seed


@pytest.fixture(autouse=True)
def fresh():
    runner.stop_all()
    seed.reset()
    yield
    runner.stop_all()


@pytest.fixture
def conn():
    with db.connect() as c:
        yield c
