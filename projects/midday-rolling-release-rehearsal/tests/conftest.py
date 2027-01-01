import pytest

from rollout import lab


@pytest.fixture(autouse=True, scope="session")
def shorter_warmup():
    """The warm-up only settles the traffic, so the tests keep it short."""
    before, lab.WARMUP = lab.WARMUP, 1
    yield
    lab.WARMUP = before
