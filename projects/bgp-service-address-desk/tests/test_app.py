from fastapi.testclient import TestClient

from svcaddress.main import app
from svcaddress.sample import sample

client = TestClient(app)


def check(files):
    r = client.post("/api/check", json=files)
    assert r.status_code == 200, r.text
    return r.json()


def cell(result, service, scenario):
    row = next(s for s in result["services"] if s["name"] == service)
    return row["states"][result["scenarios"].index(scenario)]


def test_sample_faults_are_found():
    result = check(sample())
    assert cell(result, "video-edge", "normal") == "down"
    assert cell(result, "game-api", "normal") == "up"
    assert cell(result, "results-feed", "lose edge-a") == "down"
    assert cell(result, "game-api", "lose edge-a") == "up"


def test_applying_fixes_in_turn_makes_every_address_survive():
    files = sample()
    for _ in range(12):
        result = check(files)
        fixes = [f["fix"] for f in result["findings"] if f["fix"]]
        if not fixes:
            break
        r = client.post("/api/fix", json={**files, "fix": fixes[0]["id"]})
        assert r.status_code == 200, r.text
        assert r.json() != files
        files = r.json()
    assert result["findings"] == []
    for row in result["services"]:
        assert set(row["states"]) == {"up"}, row


def test_wrong_asn_on_router_takes_services_down():
    files = sample()
    files["routers"] = files["routers"].replace("remote-as 64512", "remote-as 64999")
    result = check(files)
    assert cell(result, "game-api", "normal") == "down"
    assert any("64999" in f["why"] for f in result["findings"])


def test_bad_input_names_the_box():
    for box, text in (("cluster", "a: [1"), ("cluster", "x: &a 1\ny: *a"), ("routers", "hello"), ("dns", "nonsense")):
        r = client.post("/api/check", json={**sample(), box: text})
        assert r.status_code == 422 and r.json()["box"] == box, (box, r.text)


def test_page_and_sample_are_served():
    assert "Service address desk" in client.get("/").text
    assert client.get("/api/sample").json() == sample()
    assert client.get("/health").json()["ok"]
