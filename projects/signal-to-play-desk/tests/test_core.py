from fastapi.testclient import TestClient

from signaldesk import core
from signaldesk.api import app

client = TestClient(app)


def account(key, **view):
    return next(a for a in client.post("/api/rank", json=view).json()["accounts"] if a["key"] == key)


def test_draft_from_the_template_can_be_sent():
    d = client.post("/api/draft", json={"account": "harbor"}).json()
    assert d["problems"] == []
    assert client.post("/api/send", json={"account": "harbor", "draft": d["draft"]}).json()["sent"] is True


def test_send_is_blocked_for_invented_number_private_signal_and_promise():
    for bad in ("Harbor Foods is using 45 of 40 seats. [s01]", "We saw you on our pricing page.", "We guarantee it works.",
                "Your team doubled last year.", "Harbor Foods is growing. [s99]"):
        r = client.post("/api/send", json={"account": "harbor", "draft": "Hi team,\n" + bad}).json()
        assert r["sent"] is False and r["problems"], bad


def test_private_signal_cannot_be_cited():
    sigs = core.resolve([])[0]["cobalt"]
    assert core.check("Someone read it 4 times. [s06]", sigs)


def test_opted_out_and_open_ticket_never_send():
    for key in ("orchard", "juniper"):
        assert account(key, weights={"product": 3, "intent": 3})["send"] is False
        assert client.post("/api/send", json={"account": key, "draft": "Hi team,"}).status_code == 409


def test_lookalike_domain_waits_for_a_person_and_then_counts():
    assert [h["id"] for h in client.post("/api/rank", json={}).json()["held"]] == ["s10"]
    assert account("sable", joined=["s10"])["score"] > account("sable")["score"]


def test_weights_move_the_ranking():
    order = [a["key"] for a in client.post("/api/rank", json={"weights": {"product": 0}}).json()["accounts"]]
    assert order != [a["key"] for a in client.post("/api/rank", json={}).json()["accounts"]]


def test_a_greeting_or_a_citation_up_front_does_not_cover_the_rest_of_the_line():
    sigs = core.resolve([])[0]["harbor"]
    assert core.check("Hi team, we cut overtime in half.", sigs)
    assert core.check("Hi Harbor Foods team, [s01] 39 of 40 seats are taken, and our lead is asking about a warehouse, would you expand?", sigs)
    assert core.check("Hi Harbor Foods team,\nHarbor Foods is using 39 of 40 seats. [s01]\nWould a short call help?\nThanks", sigs) == []
