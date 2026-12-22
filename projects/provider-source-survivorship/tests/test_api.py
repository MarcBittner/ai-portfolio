from fastapi.testclient import TestClient

from provider_survivorship.api import app
from provider_survivorship.data import LOADS, PROVIDERS

client = TestClient(app)


def test_guided_path():
    assert client.get("/health").status_code == 200
    assert "which source wins" in client.get("/").text
    run = client.post("/api/run", json={"as_of": LOADS[1]}).json()
    assert run["changed_since_last_load"]
    line = client.post("/api/lineage", json={"as_of": LOADS[1], "npi": PROVIDERS[1][0], "field": "license_status"}).json()
    assert line["candidates"][0]["won"]
    findings = client.post("/api/standards", json={"ddl": client.get("/api/meta").json()["sample_ddl"]}).json()
    assert findings["findings"]


def test_bad_requests_are_refused():
    assert client.post("/api/run", json={"as_of": 1}).status_code == 422
    assert client.post("/api/run", json={"overrides": {"phone": "nobody"}}).status_code == 422
