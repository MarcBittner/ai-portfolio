import os

import pytest

from rehearsal import cluster, plan, sample
from rehearsal.files import Plan
from rehearsal.run import rehearse


@pytest.fixture(scope="session", autouse=True)
def templates():
    if "DATABASE_URL" not in os.environ:
        pytest.exit("Set DATABASE_URL to a PostgreSQL server with wal_level=logical.", 2)
    cluster.prepare()


@pytest.fixture
def make():
    return lambda **more: Plan(**sample.start() | more)


@pytest.fixture
def run(make):
    return lambda **more: rehearse(make(**more))


@pytest.fixture
def fixed():
    """The plan with the first fix of each finding, or with the fixes whose label starts with one of `only`."""

    def go(p, result, *only):
        for f in result["findings"]:
            for x in f["fixes"][: None if only else 1]:
                if not only or x["label"].startswith(only):
                    p = plan.patched(p, plan.Patch(**x["patch"]))
        return p

    return go
