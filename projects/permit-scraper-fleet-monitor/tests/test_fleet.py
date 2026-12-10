from fastapi.testclient import TestClient

from fleet import agent, portals, scrape
from fleet.api import app
from fleet.evaluate import evaluate

client = TestClient(app)


def checks_for(county, change, spec=None):
    res, rows = scrape.run(county, spec or scrape.baseline_spec(county), change)
    return {c["id"]: c["ok"] for c in scrape.contract(county, res.status, rows)}, rows


def test_baseline_scrapers_pass_and_read_exactly():
    for county in portals.COUNTIES:
        ok, rows = checks_for(county, "none")
        assert all(ok.values()), (county, ok)
        assert rows == portals.records(county)


def test_day_first_dates_are_caught_although_the_page_parses():
    ok, rows = checks_for("harbor", "dayfirst")
    assert ok["fetch"] and ok["rows"]
    assert not (ok["window"] and ok["anchor"] and ok["fields"])


def test_fee_column_is_caught_by_history_not_by_shape():
    ok, rows = checks_for("mesa", "feecolumn")
    assert ok["fields"] and ok["permit_no"] and ok["window"]
    assert not ok["median"] and not ok["anchor"]


def test_first_candidate_with_the_fee_column_is_rejected():
    out = agent.investigate("mesa", scrape.baseline_spec("mesa"), "feecolumn", use_model=False)
    assert not out["attempts"][0]["ok"] and "Fee paid" in out["attempts"][0]["what"]
    assert out["proposal"]["spec"]["fields"]["valuation"]["sel"] == ".c-jv"


def test_captcha_is_escalated_never_worked_around():
    out = agent.investigate("lakeview", scrape.baseline_spec("lakeview"), "login", use_model=False)
    assert out["proposal"] is None and "CAPTCHA" in out["escalate"]


def test_rate_limit_changes_only_the_fetch_delay():
    out = agent.investigate("pine", scrape.baseline_spec("pine"), "ratelimit", use_model=False)
    assert out["proposal"]["diff"] == ["- fetch.delay_s: 1", "+ fetch.delay_s: 6"]


def test_a_wrong_model_mapping_cannot_get_through(monkeypatch):
    wrong = ('{"permit_no": "Permit #", "issued": "Issued", "type": "Type", "address": "Address", '
             '"valuation": "Fee paid"}')
    monkeypatch.setattr(agent, "gateway_chat", lambda *a, **k: {"text": wrong, "ms": 1})
    out = agent.investigate("mesa", scrape.baseline_spec("mesa"), "feecolumn")
    assert [a["source"] for a in out["attempts"]][:2] == ["model", "model"]
    assert not out["attempts"][0]["ok"] and out["proposal"]["source"] == "rules"


def test_garbage_model_answers_are_discarded(monkeypatch):
    for text in ("no idea", '{"permit_no": ["x"]}', "{broken"):
        monkeypatch.setattr(agent, "gateway_chat", lambda *a, text=text, **k: {"text": text, "ms": 1})
        out = agent.investigate("cedar", scrape.baseline_spec("cedar"), "renamed")
        assert out["proposal"]["source"] == "rules"


def test_nothing_changes_until_a_person_merges():
    h = {"x-session": "t1"}
    night = client.post("/api/overnight", headers=h).json()
    assert night["red"] == 5 and night["wrong_held"] > 0
    assert client.post("/api/merge/cedar", headers=h).status_code == 409
    assert client.post("/api/investigate/cedar?model=false", headers=h).json()["proposal"]
    assert client.get("/api/fleet", headers=h).json()["red"] == 5
    assert client.post("/api/merge/cedar", headers=h).json()["red"] == 4
    client.post("/api/investigate/harbor?model=false", headers=h)
    assert client.post("/api/reject/harbor", headers=h).json()["red"] == 4
    assert client.post("/api/merge/harbor", headers=h).status_code == 409
    assert client.post("/api/reset", headers=h).json()["red"] == 0


def test_pages_and_unknown_county():
    assert client.get("/health").json() == {"ok": True}
    assert "Permit scraper fleet monitor" in client.get("/").text
    assert "Cedar Flats" in client.get("/portal/cedar").text
    assert client.post("/api/investigate/nowhere").status_code == 404


def test_eval_gate():
    report = evaluate()
    assert report["pass"], report["rows"]
