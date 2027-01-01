import os
import uuid

import pytest

from citygate import cities as city_files
from citygate import db

os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/app")


@pytest.fixture(scope="session")
def cities():
    return city_files.load_cities()


@pytest.fixture(scope="session")
def pool(cities):
    pool = db.pool(db.set_up(cities), size=1)
    yield pool
    pool.close()


@pytest.fixture
def space():
    return uuid.uuid4().hex[:24]
