import pytest

from dataset_builder import engine


@pytest.fixture(scope="session")
def bench():
    return engine.benchmark(7)
