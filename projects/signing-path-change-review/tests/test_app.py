from fastapi.testclient import TestClient

from signingpath.main import create_app


def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<div id=root></div>")
    (tmp_path / "assets" / "app.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health_and_built_files(tmp_path):
    c = client(tmp_path)
    assert c.get("/health").json() == {"ok": True}
    assert "root" in c.get("/").text
    assert c.get("/assets/app.js").text == "1"


def test_pasted_input_cannot_leave_the_page(tmp_path):
    policy = client(tmp_path).get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy


def test_nothing_outside_the_build_is_served(tmp_path):
    c = client(tmp_path)
    assert c.get("/assets/..%2f..%2fmain.py").status_code == 404
    assert c.get("/nope").status_code == 404
    assert c.post("/", content=b"x").status_code == 405


def test_health_answers_without_a_build(tmp_path):
    c = TestClient(create_app(tmp_path / "missing"))
    assert c.get("/health").status_code == 200
    assert c.get("/").status_code == 503
