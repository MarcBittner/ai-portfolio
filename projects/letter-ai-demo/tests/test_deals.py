from conftest import events
from revfloor import signals
from revfloor.data import DEAL_BY_ID, DEALS


def test_scores_are_stable_and_ordered():
    s = {d.id: signals.score_of(signals.signals_for(d)) for d in DEALS}
    assert s["D-104"] < 50 < s["D-110"]
    assert signals.label_of(s["D-104"]) == "At risk"
    assert signals.label_of(s["D-110"]) == "Healthy"


def test_northgate_signals_name_the_missing_buyer_and_quiet_champion():
    kinds = {x.kind for x in signals.signals_for(DEAL_BY_ID["D-104"])}
    assert {"no_economic_buyer", "champion_quiet", "no_next_step", "budget"} <= kinds


def test_every_citation_in_signals_exists():
    for d in DEALS:
        ids = {x.id for x in d.snippets}
        for sg in signals.signals_for(d):
            assert set(sg.cites) <= ids


def test_etag_revalidates_with_304(client):
    r = client.get("/api/deals")
    tag = r.headers["etag"]
    assert r.status_code == 200 and len(r.json()["items"]) == 10
    r2 = client.get("/api/deals", headers={"If-None-Match": tag})
    assert r2.status_code == 304 and r2.content == b""


def test_stage_change_changes_etag(client):
    tag = client.get("/api/deals").headers["etag"]
    assert client.patch("/api/deals/D-101", json={"stage": "Proposal"}).status_code == 200
    assert client.get("/api/deals").headers["etag"] != tag


def test_locked_deal_is_refused_with_reason(client):
    r = client.patch("/api/deals/D-105", json={"stage": "Negotiation"})
    assert r.status_code == 409 and r.json()["code"] == "locked"
    assert "legal review" in r.json()["detail"]


def test_cannot_skip_a_stage(client):
    r = client.patch("/api/deals/D-106", json={"stage": "Proposal"})
    assert r.status_code == 409 and r.json()["code"] == "skip"


def test_state_is_per_session(client):
    client.patch("/api/deals/D-101", json={"stage": "Proposal"})
    from fastapi.testclient import TestClient

    from revfloor.api import app

    with TestClient(app) as other:
        item = next(i for i in other.get("/api/deals").json()["items"] if i["id"] == "D-101")
    assert item["stage"] == "Evaluation"


def test_brief_streams_lines_with_valid_citations(client):
    r = client.post("/api/deals/D-104/brief")
    ev = events(r.text)
    assert ev[0][0] == "start" and ev[-1][0] == "done"
    ids = {s.id for s in DEAL_BY_ID["D-104"].snippets}
    cites = [c for e, d in ev if e == "line" for c in d["cites"]]
    assert cites and set(cites) <= ids
    text = "".join(d["t"] for e, d in ev if e == "token")
    assert "Northgate Freight is in Proposal for $268k" in text
    assert ev[-1][1]["removed"] == []


def test_ungrounded_lines_are_removed_before_they_stream(client):
    r = client.post("/api/deals/D-104/brief?embellish=true")
    ev = events(r.text)
    text = "".join(d["t"] for e, d in ev if e == "token")
    assert "40 percent" not in text and "91 percent" not in text
    reasons = [x["reason"] for x in ev[-1][1]["removed"]]
    assert len(reasons) == 2
    assert any("does not exist" in x for x in reasons) and any("no source cited" in x for x in reasons)


def test_unknown_deal_404(client):
    assert client.get("/api/deals/D-999").status_code == 404
