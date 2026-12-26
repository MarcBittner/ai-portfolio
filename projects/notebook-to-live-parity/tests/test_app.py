import pytest
from fastapi.testclient import TestClient

from paritydesk.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"ok": True}


@pytest.mark.parametrize("name", ["headlines", "bars", "model"])
def test_sample_files_are_never_kept_by_a_cache(name):
    r = client.get(f"/sample/{name}")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "private, no-store"
    assert len(r.text.splitlines()) > 40
    assert client.head(f"/sample/{name}").headers["cache-control"] == "private, no-store"


def test_unknown_sample_is_refused():
    assert client.get("/sample/passwd").status_code == 422
    assert client.get("/sample/..%2F..%2Fpyproject").status_code in (404, 422)
