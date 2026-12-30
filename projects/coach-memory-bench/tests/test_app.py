from fastapi.testclient import TestClient

from coachmem.main import app


def test_health():
    assert TestClient(app).get("/health").json() == {"ok": True}
