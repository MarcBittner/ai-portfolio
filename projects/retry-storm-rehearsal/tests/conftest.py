import pytest

from retrystorm.model import Client, Hop, Pool, System


@pytest.fixture
def one_hop():
    """400 calls/s of capacity behind one proxy that retries a 1 s timeout twice."""

    def build(rate=280, tries=3, **pool):
        hop = Hop("quota", tries=tries, per_try=1.0, retry_timeout=True, retry_status=True, retry_reset=True)
        defaults = {"pods": 4, "slots_per_pod": 8, "service_s": 0.08, "backlog_per_pod": 2048}
        return System(rate, Client(tries=1, timeout=30), [hop], Pool(**{**defaults, **pool}), good_within=5)

    return build
