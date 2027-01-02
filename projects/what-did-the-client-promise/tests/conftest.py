import os

import pytest

if not os.environ.get("DATABASE_URL"):
    raise pytest.UsageError("DATABASE_URL must point to an empty PostgreSQL database")


@pytest.fixture(scope="session", autouse=True)
def database():
    from callprep import db

    db.reset()
    yield
    db.close()
