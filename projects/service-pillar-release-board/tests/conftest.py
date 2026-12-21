import pytest

from pillarboard import seed


@pytest.fixture(autouse=True)
def data(db):
    seed.run(force=True)
