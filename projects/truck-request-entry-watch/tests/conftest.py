import pytest

from truckentry.data import build
from truckentry.read import load_recorded, read_request


@pytest.fixture(scope="session")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("requests")


@pytest.fixture(scope="session")
def world(folder):
    return build(folder)


@pytest.fixture(scope="session")
def readings(world, folder):
    recorded = load_recorded()
    return {item["id"]: read_request(item, folder, recorded) for item in world["past"] + world["stream"]}


@pytest.fixture
def client_system(tmp_path):
    from truckentry.clientsystem import serve

    server = serve(tmp_path / "client.db")
    yield server.url
    server.stop()
