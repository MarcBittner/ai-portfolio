from fastapi.testclient import TestClient

from alertreplay.main import create_app


def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>plan</title>")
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
    assert c.get("/nothing").status_code == 404
    assert c.get("/..%2f..%2fetc%2fpasswd").status_code == 404
