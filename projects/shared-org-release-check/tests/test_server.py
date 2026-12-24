from fastapi.testclient import TestClient

from orgrelease.main import create_app


def client(tmp_path, built=True):
    if built:
        (tmp_path / "index.html").write_text("<title>Release check</title>")
        (tmp_path / "main.js").write_text("void 0")
        (tmp_path / "secret.txt").write_text("no")
    return TestClient(create_app(tmp_path))


def test_health_needs_no_build(tmp_path):
    assert client(tmp_path, built=False).get("/health").json() == {"status": "ok"}


def test_serves_the_page_and_script_with_a_strict_policy(tmp_path):
    c = client(tmp_path)
    page = c.get("/")
    assert page.status_code == 200 and "Release check" in page.text
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert c.get("/main.js").headers["content-type"].startswith("text/javascript")


def test_serves_nothing_else_and_accepts_no_uploads(tmp_path):
    c = client(tmp_path)
    for path in ["/secret.txt", "/..%2Fsecret.txt", "/nope", "/openapi.json"]:
        assert c.get(path).status_code == 404, path
    assert c.post("/", content=b"x").status_code == 405


def test_an_unbuilt_app_says_so_without_a_gateway_error(tmp_path):
    assert client(tmp_path, built=False).get("/").status_code == 409
