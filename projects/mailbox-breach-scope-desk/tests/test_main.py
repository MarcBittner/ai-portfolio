from fastapi.testclient import TestClient

from breachscope.main import create_app


def built(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "assets" / "app.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_page_assets_and_health(tmp_path):
    client = built(tmp_path)
    assert client.get("/health").json() == {"status": "ok"}
    assert "page" in client.get("/").text
    assert client.get("/assets/app.js").status_code == 200


def test_health_is_not_ok_without_the_built_page(tmp_path):
    assert TestClient(create_app(tmp_path)).get("/health").status_code == 409


def test_the_browser_is_told_to_send_nothing(tmp_path):
    policy = built(tmp_path).get("/").headers["content-security-policy"]
    assert "connect-src 'none'" in policy
    assert "form-action 'none'" in policy
    assert "default-src 'none'" in policy


def test_the_server_takes_no_log(tmp_path):
    client = built(tmp_path)
    assert client.post("/", content="log").status_code == 405
    assert client.put("/health", content="log").status_code == 405


def test_a_wrong_address_leads_back_and_is_not_kept(tmp_path):
    client = built(tmp_path)
    for path in ("/nope", "/people.csv", "/assets/none.js"):
        answer = client.get(path)
        assert answer.status_code == 404
        assert 'href="/"' in answer.text
        assert answer.headers["cache-control"] == "private, no-store"


def test_a_head_request_is_answered(tmp_path):
    client = built(tmp_path)
    assert client.head("/").status_code == 200
    assert client.head("/health").status_code == 200
