"""The server: the page, its data, one county as JSON, and clear refusals."""
from fastapi.testclient import TestClient

from countypeak.app import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok", "counties": 3143}


def test_one_county():
    body = client.get("/api/county/20089").json()
    assert body["name"] == "Jewell County" and body["state"] == "Kansas"
    assert body["largest"] == {"census": 1900, "people": 19420}
    assert body["now"] == 2932
    assert body["counts"]["2020"] == 2932 and len(body["counts"]) == 13
    assert body["bordersSince"] == 1870


def test_a_census_that_did_not_count_the_county_is_null():
    body = client.get("/api/county/02063").json()
    assert body["counts"]["1900"] is None and body["bordersSince"] is None


def test_unknown_and_malformed_codes():
    assert client.get("/api/county/99999").status_code == 404
    assert client.get("/api/county/abc").status_code == 422
    assert client.get("/api/county/000000000").status_code == 422
    assert client.get("/nothing").status_code == 404


def test_data_file_is_served_compressed():
    reply = client.get("/atlas.json", headers={"accept-encoding": "gzip"})
    assert reply.status_code == 200 and reply.headers["content-encoding"] == "gzip"
    assert len(reply.json()["counties"]) == 3143


def test_nothing_outside_the_built_page_is_served():
    for path in ("/assets/%2e%2e/%2e%2e/pyproject.toml", "/..%2fpyproject.toml"):
        assert client.get(path).status_code == 404
