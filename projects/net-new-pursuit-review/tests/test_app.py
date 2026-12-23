from fastapi.testclient import TestClient

from pursuit import ai, rules
from pursuit.api import app
from pursuit.data import seed

client = TestClient(app)


def deals():
    return {d["key"]: d for d in seed()}


def test_verdicts():
    d = deals()
    assert rules.verdict(d["vantage"])[0] == "Pursue"
    assert rules.verdict(d["northwind"])[0] == "Walk away"
    assert rules.verdict(d["tessel"])[0] == "Close the gaps"
    assert rules.verdict(d["orchard"])[0] == "Walk away"


def test_commit_backed_by_evidence_is_below_rep_commit():
    s = rules.summary(seed())
    assert (s["commit"], s["backed"]) == (5_700_000, 3_900_000)


def test_poc_gate_opens_only_when_every_condition_holds():
    client.post("/api/reset")
    r = client.post("/api/deals/calder/start")
    assert r.status_code == 409 and "at least 2 success criteria" in r.json()["detail"]
    client.post("/api/deals/calder/criteria", json={"test": "Image retrieval", "target": "", "agreed": True})
    assert "no measurable target" in client.post("/api/deals/calder/start").json()["detail"]
    client.delete("/api/deals/calder/criteria/1")
    client.post("/api/deals/calder/criteria",
                json={"test": "Image retrieval", "target": "under 2 seconds", "agreed": True})
    assert client.post("/api/deals/calder/start").status_code == 200
    client.post("/api/deals/calder/weeks", json={"weeks": 9})
    assert "6 week limit" in client.post("/api/deals/calder/start").json()["detail"]


def test_evidence_needs_a_note_and_changes_the_verdict():
    client.post("/api/reset")
    url = "/api/deals/tessel/evidence"
    assert client.post(url, json={"letter": "buyer", "score": 2, "note": " "}).status_code == 422
    for letter in ("buyer", "metrics", "criteria", "process", "paper"):
        board = client.post(url, json={"letter": letter, "score": 2, "note": "Buyer confirmed"}).json()
    assert next(d for d in board["deals"] if d["key"] == "tessel")["verdict"] == "Pursue"


def test_tco_payback():
    t = rules.tco(100, 400, 0, 0, 800, 200, 0, 0)
    assert t == {"incumbent": 200_000, "proposed": 180_000, "saving": 20_000, "payback_months": 48}
    assert rules.tco(100, 100, 0, 0, 800, 200, 0, 0)["payback_months"] is None


def test_model_draft_is_checked():
    deal, gaps = deals()["orchard"], [("Pain", "What hurts?"), ("Champion", "Who argues for us?")]
    good = ai.brief(deal, gaps, chat=lambda *_: ("Open well.\n**Pain**: What broke?\nChampion: Who cares?", "m"))
    assert good["source"] == "m"
    bad = ai.brief(deal, gaps, chat=lambda *_: ("Pain: What broke?", "m"))
    assert bad["source"].startswith("Standard") and "Champion" in bad["checked"]


def test_page_and_health():
    assert client.get("/health").status_code == 200
    assert "Net-new pursuit review" in client.get("/").text
