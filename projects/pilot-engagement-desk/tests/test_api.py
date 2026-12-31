from fastapi.testclient import TestClient

from pilotdesk import data
from pilotdesk.api import app

c = TestClient(app)


def body(name="typical", **over):
    return {**{k: v for k, v in data.EXAMPLES[name].items() if k != "label"}, **over}


def test_page_and_health():
    assert c.get("/health").json() == {"status": "ok"}
    assert "made up" in c.get("/").text
    assert c.get("/app.js").status_code == 200


def test_scope_returns_verdict_and_sheet():
    r = c.post("/api/scope", json=body()).json()
    assert r["verdict"] == "Start after fixes" and "Before we start:" in r["sheet"]


def test_wrong_input_names_the_field():
    r = c.post("/api/scope", json=body(patients=-1))
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "patients"


def test_portfolio_worst_first_and_actions_change_it():
    before = c.get("/api/portfolio").json()
    assert before[0]["id"] == "northwind" and len(before) == 4
    after = {r["id"]: r for r in c.get("/api/portfolio?done=n2&done=n3&met=northwind").json()}
    assert after["northwind"]["status"] != "At risk"


def test_oversized_request_is_refused():
    assert c.post("/api/scope", json=body(decision="x" * 20_000)).status_code == 413
