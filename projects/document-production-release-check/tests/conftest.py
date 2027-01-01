import pytest

from sendcheck import build, checks, gen


@pytest.fixture(scope="session")
def collection():
    return gen.generate()


@pytest.fixture(scope="session")
def db_path(tmp_path_factory, collection):
    path = tmp_path_factory.mktemp("data") / "data.sqlite"
    build.build(path, collection)
    return path


@pytest.fixture(scope="session")
def store(db_path):
    return checks.Store(db_path)


def trap_family(collection, trap_id):
    return next(f for f, t in collection.trap_of.items() if t[0] == trap_id)
