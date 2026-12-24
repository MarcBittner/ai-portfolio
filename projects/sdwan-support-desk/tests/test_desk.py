import pytest
from fastapi.testclient import TestClient

from sdwandesk import llm, notes, tickets, turnup
from sdwandesk.api import app

client = TestClient(app)
RIGHT = {"T-1041": "sla", "T-1042": "asn", "T-1043": "nat", "T-1044": "alg", "T-1045": "track"}


@pytest.mark.parametrize("tid", list(RIGHT))
def test_only_the_right_fix_passes(tid):
    t = tickets.BY_ID[tid]
    assert not all(r["ok"] for r in tickets.test_fix(tid, t["fixes"][0]["id"])["before"])
    passing = [f["id"] for f in t["fixes"] if tickets.test_fix(tid, f["id"])["passes"]]
    assert passing == [RIGHT[tid]]


def test_shortcuts_fail_for_the_stated_reason():
    pinned = tickets.test_fix("T-1041", "pin")["after"]
    assert [r["id"] for r in pinned if not r["ok"]] == ["survive"]
    open_all = tickets.test_fix("T-1043", "anyany")["after"]
    assert "guest" in [r["id"] for r in open_all if not r["ok"]]
    swapped = tickets.test_fix("T-1045", "swap")["after"]
    assert [r["id"] for r in swapped if not r["ok"]] == ["failback"]


def test_testing_a_fix_does_not_change_the_ticket():
    before = tickets.view("T-1042")
    tickets.test_fix("T-1042", "asn")
    assert tickets.view("T-1042") == before


def test_queue_and_drafts():
    q = client.get("/api/tickets").json()
    assert len(q) == 5 and q[0]["priority"] == "P1"
    d = client.post("/api/tickets/T-1041/draft", json={"fix": "sla"}).json()
    assert "NLF-OH-204471" in d["carrier"] and "Maple" not in d["carrier"]
    assert client.post("/api/tickets/T-1043/draft", json={"fix": "nat"}).json()["carrier"] is None
    assert client.post("/api/tickets/T-1043/draft", json={"fix": "anyany"}).status_code == 409
    assert client.post("/api/tickets/T-9/test", json={"fix": "nat"}).status_code == 404


def test_model_text_is_checked(monkeypatch):
    facts = notes.customer_template("T-1041", "sla")
    assert notes.validate(facts, "We moved your calls to the healthy line.") is None
    assert "99" in notes.validate(facts, "Calls are now 99% better.")
    assert "promise" in notes.validate(facts, "We guarantee this is fixed.")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://example.invalid")
    monkeypatch.setattr(
        llm, "chat", lambda *a, **k: llm.Reply("Fixed within 2 hours.", "free", "m")
    )
    d = notes.draft("T-1041", "sla", True)
    assert d["rejected"] and d["customer"] == facts


def test_turn_up_blocks_a_bad_order_then_writes_config():
    bad = client.post("/api/turnup", json=turnup.SAMPLE.model_dump()).json()
    failed = {c["label"] for c in bad["checks"] if not c["ok"]}
    assert failed == {"No two subnets overlap", "Voice reservation fits inside the upload speed"}
    assert bad["config"] is None
    good = turnup.SAMPLE.model_copy(update={"guest": "10.30.30.0/24", "voice_mbps": 10})
    out = turnup.plan(good)
    assert out["ok"] and "set remote-as 64500" in out["config"]
    assert out["config"].count("set nat enable") == 3


def test_site_name_cannot_inject_config():
    o = turnup.SAMPLE.model_copy(
        update={"site": "x\nconfig system admin", "guest": "10.30.30.0/24", "voice_mbps": 10}
    )
    assert not turnup.plan(o)["ok"]
