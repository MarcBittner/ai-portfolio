import json
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from airledger.main import app

client = TestClient(app)


def open_page():
    return client.post("/api/workspaces", json={}).json()


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "TV airing" in client.get("/").text
    assert client.get("/nowhere").status_code == 404
    assert client.get("/api/nowhere").json()["detail"]
    assert "ROW_NUMBER" in client.get("/api/query").text


def test_a_hold_answers_409_with_its_reason():
    v = open_page()
    r = client.post(f"/api/workspaces/{v['id']}/reports", json={"seq": v["seq"]})
    assert r.status_code == 409 and "KLO2" in r.json()["detail"]


def test_the_whole_path():
    v = open_page()
    at = f"/api/workspaces/{v['id']}"
    for i in range(4):
        v = client.post(f"{at}/next", json={"next": i}).json()
    v = client.post(f"{at}/reports?base=1", json={"seq": v["seq"]}).json()
    assert [r["version"] for r in v["reports"]] == [1, 2] and v["current"] and v["base"]["version"] == 1
    assert client.post(f"{at}/note?base=1").json()["source"] == "template"
    assert client.post(f"{at}/note?base=2").status_code == 409


def test_an_unknown_workspace_is_404_and_can_be_rebuilt():
    assert client.get("/api/workspaces/gone").status_code == 404
    v = client.post("/api/workspaces", json={"started": "sample", "steps": [{"next": 0}, {"next": 1}, {"send": True}]}).json()
    assert len(v["reports"]) == 2 and v["queue"]["place"] == 2


def test_bad_input_gets_a_sentence():
    v = open_page()
    at = f"/api/workspaces/{v['id']}/messages"
    assert client.post(at, json={"paste": "x" * 60_001}).json()["detail"].startswith("That is too long")
    assert client.post(at, json={"paste": " \n "}).status_code == 409
    r = client.post(at, json={"paste": "{}\nnull\n\u0000"}).json()
    assert [x["row"] for x in r["outcome"]["refused"]] == [1, 2, 3]


def test_twenty_double_clicks_at_once_deliver_one_message():
    v = open_page()
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda _: client.post(f"/api/workspaces/{v['id']}/next", json={"next": 0}), range(20)))
    assert {a.status_code for a in answers} == {200}
    assert client.get(f"/api/workspaces/{v['id']}").json()["counts"]["deliveries"] == 86


def test_what_a_visitor_pastes_is_not_cached():
    v = open_page()
    r = client.get(f"/api/workspaces/{v['id']}")
    assert r.headers["cache-control"] == "private, no-store" and json.loads(r.text)["id"] == v["id"]


def test_a_request_that_hides_its_size_is_turned_away():
    r = client.post("/api/workspaces", content=iter([b"{}"]), headers={"content-type": "application/json"})
    assert r.status_code == 411 and "length" in r.json()["detail"]
