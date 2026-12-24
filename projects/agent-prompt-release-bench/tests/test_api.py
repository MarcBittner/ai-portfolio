import json

import pytest
from fastapi.testclient import TestClient

from releasebench import ai
from releasebench.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    ai._answers.clear()
    ai._spent.clear()


@pytest.fixture
def bench():
    s = client.get("/api/sample").json()
    return {"published": s["versions"][0]["definition"], "draft": s["draft"], "cases": s["cases"]}


def repair(bench):
    bench["draft"]["read"]["total_rule"] = "labelled"
    bench["draft"]["decide"]["split_days"] = 30
    return bench


PAPERS = {"number": 4, "replaces": 3, "reason": "Ticket 118"}


def test_release_is_refused_then_opens_after_the_repair(bench):
    refused = client.post("/api/release", json=bench | PAPERS)
    assert refused.status_code == 409 and "R04, R05, R13" in refused.json()["error"]
    done = client.post("/api/release", json=repair(bench) | PAPERS)
    assert done.status_code == 200
    log, design = done.json()["version"]["log"], done.json()["version"]["design"]
    assert "The first amount -> The amount called the total (tests that see it: R02, R03, R07)" in log
    assert "14 of 15 pass, 10 before" in log and "- R15:" in log and "+total: Take the amount" in log
    assert "Count earlier orders: Last 30 days" in design


def test_the_server_does_not_believe_a_claimed_result(bench):
    assert client.post("/api/release", json=bench | PAPERS | {"may_publish": True}).status_code == 422


def test_rollback_goes_through_and_names_what_it_breaks(bench):
    b = repair(bench)
    back = {"published": b["draft"], "draft": b["published"], "cases": b["cases"], "kind": "rollback",
            "number": 5, "replaces": 4, "restores": 3, "reason": "Vendor names went missing"}
    log = client.post("/api/release", json=back).json()["version"]["log"]
    assert "Rollback to the settings of version 3" in log and "Worked before and fails now:\n- R02" in log
    assert "Last 30 days -> Do not count them (tests that see it: R06)" in log
    assert client.post("/api/release", json=back | {"restores": None}).status_code == 422


def test_a_model_run_with_stand_ins_cannot_be_published(bench, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/release", json=repair(bench) | PAPERS | {"runner": "model"})
    assert r.status_code == 409 and "stood in for 30 readings" in r.json()["error"]
    assert r.json()["report"]["answered_by"] == "rules"


def test_a_model_run_is_counted_and_named_as_evidence(bench, monkeypatch):
    right = {c["request"]["email"]: c["expected"] for c in bench["cases"]}

    async def perfect(system, user):
        want = next(v for email, v in right.items() if email.startswith(user.strip()[:60]))
        text = user
        quote = next((line for line in text.splitlines() if want["total"] and f"{want['total']:,.2f}" in line), None)
        return json.dumps({
            "total": quote and {"value": want["total"], "quote": quote},
            "category": {"value": want["category"], "quote": text.split()[0]},
            "vendor": want["vendor"] and {"value": want["vendor"], "quote": want["vendor"]}}), "test model"
    monkeypatch.setattr(ai, "gateway", perfect)
    r = client.post("/api/release", json=repair(bench) | PAPERS | {"runner": "model"})
    assert r.status_code == 200, r.json()["error"]
    assert "test model read 30 of 30" in r.json()["version"]["log"] and r.json()["report"]["passed"] == 15


def test_own_request_runs_and_can_become_a_test(bench):
    request = {"unit": "Library", "received": "2026-04-02", "email": "Roofing over the porch, total $2,300, from Ridge Co",
               "earlier": []}
    got = client.post("/api/run", json={"definition": bench["draft"], "request": request}).json()["steps"]
    assert got["decide"]["route"] == "contracting" and got["read"]["fallback"] == "no model is connected"
    facts = {"total": 2300, "category": "construction", "vendor": "Ridge Co", "route": "card"}
    right = client.post("/api/right-answer", json={"request": request, "expected": facts}).json()
    assert right["route"] == "contracting"


@pytest.mark.parametrize("change", [
    lambda b: b.update(cases=[]),
    lambda b: b.update(cases=b["cases"] + b["cases"][:1]),
    lambda b: b["cases"][0]["request"].update(email="x" * 6001),
    lambda b: b["cases"][0]["request"].update(received="2026-02-30"),
    lambda b: b["cases"][0]["expected"].update(total=-5),
    lambda b: b["draft"]["decide"].update(split_days=-1),
    lambda b: b["draft"].update(extra=1),
])
def test_wrong_input_is_named_not_crashed_on(bench, change):
    change(bench)
    r = client.post("/api/compare", json=bench)
    assert r.status_code == 422 and r.json()["error"]


def test_not_a_number_and_too_much_text():
    head = {"content-type": "application/json"}
    assert client.post("/api/compare", content=b'{"cases": NaN}', headers=head).status_code == 422
    assert client.post("/api/compare", content=b"{" * 600_000, headers=head).status_code == 413
