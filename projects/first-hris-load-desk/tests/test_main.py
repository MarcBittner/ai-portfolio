from fastapi.testclient import TestClient

from loaddesk.main import create_app


def client(tmp_path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<title>desk</title>")
    (tmp_path / "assets" / "a-1.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_health_says_whether_the_page_is_there(tmp_path):
    assert client(tmp_path).get("/health").json() == {"status": "ok", "page": True}
    assert TestClient(create_app(tmp_path / "missing")).get("/health").json()["page"] is False


def test_page_is_checked_again_but_hashed_files_are_kept(tmp_path):
    c = client(tmp_path)
    assert c.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in c.get("/assets/a-1.js").headers["cache-control"]


def test_unknown_or_outside_paths_are_not_found(tmp_path):
    c = client(tmp_path)
    for path in ("/nothing", "/assets/b.js", "/..%2f..%2fetc%2fpasswd"):
        assert c.get(path).status_code == 404


def test_a_wrong_address_gives_a_way_back(tmp_path):
    r = client(tmp_path).get("/nothing")
    assert r.status_code == 404
    assert 'href="/"' in r.text
    assert "text/html" in r.headers["content-type"]


def test_the_server_takes_no_data(tmp_path):
    assert client(tmp_path).post("/", json={"payroll": "x"}).status_code == 405


def test_the_browser_may_not_send_anything_from_the_page(tmp_path):
    policy = client(tmp_path).get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy
    assert "form-action 'none'" in policy
