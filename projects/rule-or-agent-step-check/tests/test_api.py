from fastapi.testclient import TestClient

from stepcheck.app import app


def test_routes():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert "only a rule?" in client.get("/").text
        assert client.get("/api/story").json()["items"] == 600
        assert client.get("/api/check?allowed=3").json()["steps"]
        assert client.get("/api/check?allowed=4").status_code == 422
        assert client.get("/api/check?allowed=1&before=9").status_code == 422
        package = client.get("/api/step/channel/package.zip?allowed=3")
        assert package.headers["content-type"] == "application/zip"
        assert client.get("/api/step/grade/package.zip?allowed=3").status_code == 409
        assert client.get("/api/step/nothing/package.zip").status_code == 404


def test_no_internal_words_or_null_in_what_is_shown():
    with TestClient(app) as client:
        for allowed in (1, 3, 8):
            for step in client.get(f"/api/check?allowed={allowed}").json()["steps"]:
                text = " ".join([step["name"], step["word"], *step["why"], *step.get("lines", [])])
                assert "None" not in text and "null" not in text and "_" not in text
