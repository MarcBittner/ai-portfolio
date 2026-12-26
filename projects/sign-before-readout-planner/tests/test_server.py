from fastapi.testclient import TestClient

from readout.main import create_app


def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>plan</title>")
    (tmp_path / "404.html").write_text("<a href='/'>Open the contract plan</a>")
    (tmp_path / "assets" / "a.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health_answers_with_and_without_a_build(tmp_path):
    assert TestClient(create_app(tmp_path / "missing")).get("/health").json() == {"ok": True}
    assert client(tmp_path).get("/health").status_code == 200


def test_a_new_release_reaches_a_returning_visitor(tmp_path):
    page = client(tmp_path).get("/")
    assert page.status_code == 200 and page.headers["cache-control"] == "no-cache"


def test_unknown_and_outside_paths_are_not_served(tmp_path):
    c = client(tmp_path)
    lost = c.get("/nothing")
    assert lost.status_code == 404 and "Open the contract plan" in lost.text
    assert c.get("/..%2f..%2fetc%2fpasswd").status_code == 404
