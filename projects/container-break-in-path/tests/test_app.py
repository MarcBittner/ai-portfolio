from fastapi.testclient import TestClient

from breakin.app import app

client = TestClient(app)


def run(start, applied=()):
    return client.post("/api/run", json={"start": start, "applied": list(applied)})


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "How far can they get?" in client.get("/").text


def test_apply_shuts_the_way_and_the_next_visitor_sees_the_first_files():
    first = run("storefront").json()
    assert first["outcome"] == "database" and first["fix"]["id"]
    after = run("storefront", [first["fix"]["id"]]).json()
    assert after["outcome"] == "nowhere"
    assert all(n["ok"] for n in after["needs"])
    assert after["changes"][0]["added"].startswith("resourceNames")
    assert run("storefront").json()["outcome"] == "database"


def test_refusals():
    assert run("nobody").status_code == 422
    assert run("storefront", ["made-up:change"]).status_code == 409
    assert run("storefront", ["x" * 200]).status_code == 422
    assert run("storefront", ["a"] * 9).status_code == 422
