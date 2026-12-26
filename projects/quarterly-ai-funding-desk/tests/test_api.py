import copy
import time

import pytest
from fastapi.testclient import TestClient

from fundingdesk import main
from fundingdesk.main import app

client = TestClient(app)


@pytest.fixture
def body():
    return client.get("/api/sample").json()


def test_health():
    assert client.get("/health").status_code == 200


def test_the_sample_plan_is_worth_showing(body):
    p = client.post("/api/plan", json=body).json()
    d = {r["id"]: r["decision"] for r in p["asks"]}
    assert set(d.values()) == {"fund", "hold", "merge", "stop"}
    # The clean-up claims nothing and is funded because funded work needs it.
    assert d["DATA-1"] == "fund"
    # The loudest claim does not get in.
    loudest = max(body["asks"], key=lambda a: a["claimed"])
    assert d[loudest["id"]] != "fund"
    assert p["by_claim"]["net"] < p["totals"]["net_funded"]


def test_the_incident_moves_the_plan_and_the_recorded_promises_are_kept_track_of(body):
    p = client.post("/api/plan", json=body).json()
    rec = {"inputs": copy.deepcopy(body), "decisions": {r["id"]: r["decision"] for r in p["asks"]}}
    after = copy.deepcopy(body)
    after["capacity"]["security"] -= 12
    q = client.post("/api/plan", json=after | {"recorded": rec}).json()
    assert q["since"]["overshoot"][0]["resource"] == "security"
    assert q["since"]["broken"]
    assert q["since"]["fewest"]["costs"] > 0
    assert len(q["since"]["fewest"]["broken"]) < len(q["since"]["broken"])


def test_two_visitors_do_not_see_each_other(body):
    other = copy.deepcopy(body)
    other["asks"] = other["asks"][:3]
    other["asks"][0]["needs"] = other["asks"][1]["needs"] = other["asks"][2]["needs"] = []
    assert len(client.post("/api/plan", json=other).json()["asks"]) == 3
    assert len(client.post("/api/plan", json=body).json()["asks"]) == len(body["asks"])


def test_wrong_input_is_named_not_crashed_on(body):
    bad = copy.deepcopy(body)
    bad["asks"][0]["adoption_pct"] = 150
    r = client.post("/api/plan", json=bad)
    assert r.status_code == 422
    assert "adoption_pct" in r.json()["problems"][0]
    assert client.post("/api/plan", json=body | {"force": ["NOPE"]}).status_code == 422
    must = next(a["id"] for a in body["asks"] if a["must_do"])
    assert client.post("/api/plan", json=body | {"out": [must]}).status_code == 422
    assert client.post("/api/plan", content="{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/plan", content="x" * 300_000).status_code == 413


def test_sheet_problems_come_back_as_a_list():
    r = client.post("/api/sheet", json={"text": "id,name,stage,evidence\nA,T,launch,measured"})
    assert r.status_code == 422 and r.json()["problems"][0].startswith("Line 2")


def test_the_model_has_an_hourly_limit_and_the_page_says_so(body, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(main, "briefs", [time.monotonic()] * main.BRIEFS_PER_HOUR)
    b = client.post("/api/brief", json=body).json()
    assert b["by"] == "rules" and "hourly limit" in b["note"]


def test_no_brief_without_a_plan(body):
    body["capacity"]["security"] = 0
    assert client.post("/api/plan", json=body).json()["status"] == "no_fit"
    assert client.post("/api/brief", json=body).status_code == 422


def test_sixteen_asks_answer_quickly(body):
    body["asks"] += [dict(body["asks"][-1], id=f"X{i}", name=f"Extra {i}", owner="Someone") for i in range(2)]
    start = time.perf_counter()
    assert client.post("/api/plan", json=body).status_code == 200
    assert time.perf_counter() - start < 5


def test_the_brief_names_the_broken_promise_and_speaks_to_a_committee(body):
    p = client.post("/api/plan", json=body).json()
    assert client.post("/api/brief", json=body).json()["promises"] == ""
    after = copy.deepcopy(body)
    after["capacity"]["security"] -= 12
    after["recorded"] = {"inputs": body, "decisions": {r["id"]: r["decision"] for r in p["asks"]}}
    after["force"] = client.post("/api/plan", json=after).json()["since"]["fewest"]["keep"]
    b = client.post("/api/brief", json=after).json()
    assert b["promises"] == "This plan breaks 1 promise from the recorded decision: Ticket answer assistant."
    text = {x["id"]: x["text"] for x in b["lines"]}
    assert text["AI-5"].startswith("Kept in because it was promised. $310,000 a year stands up")
    assert "Power billing check cannot start without it" in text["DATA-1"]
    assert not any(t.startswith("You ") for t in text.values())


def test_a_wrong_address_leads_back_to_the_desk():
    r = client.get("/no-such-page", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (307, "/")
    assert client.get("/api/no-such-thing", follow_redirects=False).status_code == 404
