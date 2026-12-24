from fastapi.testclient import TestClient

from stagesafe.main import create_app


def client(tmp_path):
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    return TestClient(create_app(tmp_path))


def test_health_answers_without_a_built_page(tmp_path):
    assert TestClient(create_app(tmp_path / "missing")).get("/health").json() == {"status": "ok"}


def test_the_page_may_not_send_a_pasted_config_anywhere(tmp_path):
    response = client(tmp_path).get("/")
    assert "<h1>page</h1>" in response.text
    policy = response.headers["content-security-policy"]
    assert "connect-src 'none'" in policy
    assert "form-action 'none'" in policy
    assert "unsafe-inline" not in policy


def test_there_is_no_route_that_accepts_a_config(tmp_path):
    assert client(tmp_path).post("/", content="hostname core").status_code == 405


def test_files_outside_the_web_folder_are_not_served(tmp_path):
    assert client(tmp_path).get("/..%2f..%2fetc/passwd").status_code == 404
