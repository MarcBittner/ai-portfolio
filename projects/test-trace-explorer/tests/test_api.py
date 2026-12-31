from fastapi.testclient import TestClient

from traceviewer.api import app

client = TestClient(app)


def test_page_and_the_bundle_it_names_are_served():
    page = client.get("/")
    assert page.status_code == 200 and "made up" in page.text
    for name in ("app.js", "app.css"):
        assert name in page.text
        got = client.get("/" + name)
        assert got.status_code == 200 and len(got.content) > 1000, name


def test_health_and_headers():
    r = client.get("/health")
    assert r.json() == {"ok": True}
    assert r.headers["cache-control"] == "no-store"


def test_no_other_file_is_served():
    assert client.get("/api.py").status_code == 404
    assert client.get("/..%2fapi.py").status_code == 404
