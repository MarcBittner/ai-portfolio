import pytest

from gaugetrace.build import build
from gaugetrace.engine import Plant


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """The whole chain, once: made-up raw files, the Spark job, the Delta tables."""
    out, raw = tmp_path_factory.mktemp("data"), tmp_path_factory.mktemp("raw")
    build(out, raw=raw)
    return out, raw


@pytest.fixture(scope="session")
def plant(built):
    return Plant(built[0])


@pytest.fixture(scope="session")
def whole(plant):
    return plant.run("last_good")
