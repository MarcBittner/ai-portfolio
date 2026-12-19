import pytest
from fastapi.testclient import TestClient

from intake_desk import api, pg
from intake_desk.seed import uid

if not pg.available():
    pytest.skip("PostgreSQL server binaries not found (apt install postgresql, or set PG_BIN)", allow_module_level=True)


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    app = api.create_app(tmp_path_factory.mktemp("pg"))
    with TestClient(app) as c:
        yield c


def hdr(firm: str, role: str) -> dict:
    return {"X-User": uid("user", firm, role)}


@pytest.fixture
def db(client):
    return api.State.db
