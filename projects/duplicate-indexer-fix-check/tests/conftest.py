import pytest

from dupfix import host, sets, world


@pytest.fixture
def lab():
    """Build sets of six real servers and end every one of them after the test."""
    made = []

    def build(layout=None):
        made.append(sets.ServerSet(layout))
        return made[-1]

    yield build
    for server_set in made:
        server_set.close()


def programs(server_set):
    return {name: sorted(p["project"] for p in host.programs(server_set.server(name)) if p["service"] == "indexer")
            for name in world.SERVERS}
