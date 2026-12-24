import pytest
from fastapi.testclient import TestClient

from decisiondesk.main import app
from decisiondesk.models import Portfolio
from decisiondesk.rules import plan

client = TestClient(app)
TEAM, STEERING, GOVERNANCE = "AI enablement team", "IT Steering Committee", "AI Governance Committee"


@pytest.fixture
def sample():
    return client.get("/api/sample").json()


def step(p, id_, action, who=TEAM, note=""):
    return client.post("/api/step", json={"portfolio": p, "id": id_, "action": action, "who": who, "note": note})


def item(p, id_):
    return next(i for i in p["items"] if i["id"] == id_)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "<title>" in client.get("/").text


def test_sample_shows_every_kind_of_call(sample):
    calls = {r["call"] for r in client.post("/api/plan", json=sample).json()["items"].values()}
    assert calls >= {"go", "later", "change_first", "not_ai", "no_saving", "too_small", "ask", "stop", "scale",
                     "adjust", "measure"}


def test_no_launch_without_both_committees_and_nobody_approves_their_own(sample):
    assert step(sample, "letters", "start").status_code == 409
    assert step(sample, "letters", "approve", STEERING).status_code == 409
    p = step(sample, "letters", "send").json()["portfolio"]
    own = step(p, "letters", "approve", TEAM)
    assert own.status_code == 409 and "own" in own.json()["detail"]
    p = step(p, "letters", "approve", STEERING).json()["portfolio"]
    assert step(p, "letters", "start").status_code == 409
    p = step(p, "letters", "approve", GOVERNANCE).json()["portfolio"]
    out = step(p, "letters", "start").json()["portfolio"]
    pilot = item(out, "letters")
    assert pilot["kind"] == "pilot" and pilot["log"] == []
    assert out["record"][-1]["decision"] == "Approved"


def test_changed_facts_void_an_approval(sample):
    p = step(sample, "letters", "send").json()["portfolio"]
    for who in (STEERING, GOVERNANCE):
        p = step(p, "letters", "approve", who).json()["portfolio"]
    item(p, "letters")["minutes_check"] = 9
    refused = step(p, "letters", "start")
    assert refused.status_code == 409 and "changed" in refused.json()["detail"]
    assert client.post("/api/plan", json=p).json()["items"]["letters"]["void"]
    p = step(p, "letters", "send").json()["portfolio"]
    assert item(p, "letters")["approvals"] == {}


def test_a_returned_request_can_be_sent_again(sample):
    p = step(sample, "letters", "send").json()["portfolio"]
    assert step(p, "letters", "return", GOVERNANCE).status_code == 422
    p = step(p, "letters", "return", GOVERNANCE, "Name the reviewer").json()["portfolio"]
    r = client.post("/api/plan", json=p).json()["items"]["letters"]
    assert "Name the reviewer" in r["status"] and r["can_send"] and not r["can_start"]


def test_blocked_request_cannot_be_sent(sample):
    assert step(sample, "pa-summaries", "send").status_code == 409


def test_a_no_is_recorded_with_its_reason_and_can_be_reopened(sample):
    assert step(sample, "letters", "close").status_code == 409
    p = step(sample, "rebates", "close").json()["portfolio"]
    assert p["record"][0]["decision"] == "Declined" and "rule" in p["record"][0]["reason"]
    assert "rebates" not in {i["id"] for i in p["items"]}
    p = step(p, "rebates", "reopen").json()["portfolio"]
    assert item(p, "rebates") == item(sample, "rebates") and p["record"] == []
    p = step(sample, "rfp", "close").json()["portfolio"]
    assert p["record"][0]["decision"] == "Retired"


def test_packet_has_the_figures_and_the_route(sample):
    assert client.post("/api/packet", json=sample).status_code == 409
    p = step(sample, "letters", "send").json()["portfolio"]
    text = client.post("/api/packet", json=p).json()["text"]
    assert "Formulary change letters" in text and GOVERNANCE in text and "52.8" in text


def test_log_is_read_and_bad_lines_are_named():
    good = "when,draft,check,redo,slipped,exposed\nbefore,30,0,0,no,no\nwith_ai,10,5,0,yes,no\n"
    rows = client.post("/api/log", json={"csv": good}).json()["rows"]
    assert len(rows) == 2 and rows[1]["slipped"] is True
    for bad, says in ((good + "with_ai,ten,5,0,no,no", "Line 4"), ("a,b\n1,2", "when"), ("", "empty"),
                      (good + "with_ai,nan,5,0,no,no", "Line 4"), (good + "later,1,5,0,no,no", "Line 4"),
                      (good + "with_ai,1,5,0,maybe,no", "Line 4")):
        r = client.post("/api/log", json={"csv": bad})
        assert r.status_code == 422 and says in r.json()["detail"]


def test_bad_input_is_a_422_in_plain_words(sample):
    item(sample, "letters")["volume"] = -4
    r = client.post("/api/plan", json=sample)
    assert r.status_code == 422 and r.json()["detail"] == "Check volume: it has to be greater than or equal to 0."
    assert client.post("/api/plan", json={"items": [{"kind": "x"}]}).status_code == 422
    assert client.post("/api/plan", content=b"x" * 2_000_000).status_code == 413


def test_two_items_with_one_id_are_refused(sample):
    sample["items"].append(sample["items"][0])
    assert client.post("/api/plan", json=sample).status_code == 422


def test_mail_endpoint_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/mail", json={"text": "We answer 60 questions a month."}).json()
    assert r["reader"] == "rules" and r["facts"][0]["value"] == 60
    assert client.post("/api/mail", json={"text": "  "}).status_code == 422


def test_mail_endpoint_with_a_dead_model(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert client.post("/api/mail", json={"text": "We answer 60 questions a month."}).json()["reader"] == "rules"


def test_every_answer_to_an_asker_carries_its_reason(sample):
    out = plan(Portfolio(**{k: v for k, v in sample.items()}))
    for r in out.items.values():
        assert len(r.reply) > 80


def test_nothing_is_cached():
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"


def approved(p, id_):
    p = step(p, id_, "send").json()["portfolio"]
    for who in (STEERING, GOVERNANCE):
        p = step(p, id_, "approve", who).json()["portfolio"]
    return p


def test_a_forced_request_that_cannot_be_measured_is_refused_not_a_crash(sample):
    item(sample, "letters").update(volume=0, force=True)
    r = step(sample, "letters", "send")
    assert r.status_code == 409 and "measure" in r.json()["detail"]
    item(sample, "letters").update(volume=1, build_hours=2000)
    assert step(sample, "letters", "send").status_code == 409


def test_a_pilot_started_here_and_retired_can_be_opened_again(sample):
    p = step(approved(sample, "letters"), "letters", "start").json()["portfolio"]
    item(p, "letters")["log"] = [{"when": w, "draft": 30} for w in ("before", "with_ai") for _ in range(20)]
    p = step(p, "letters", "close").json()["portfolio"]
    assert [e["decision"] for e in p["record"]] == ["Approved", "Retired"]
    r = step(p, "letters", "reopen")
    assert r.status_code == 200
    assert [e["decision"] for e in r.json()["portfolio"]["record"]] == ["Approved"]


def test_a_committee_cannot_approve_what_no_longer_passes_the_rules(sample):
    p = step(sample, "letters", "send").json()["portfolio"]
    item(p, "letters")["minutes_check"] = None
    r = step(p, "letters", "approve", STEERING)
    assert r.status_code == 409 and "rules" in r.json()["detail"]


def test_a_log_without_rows_or_with_a_huge_field_is_refused():
    head = "when,draft,check,redo,slipped,exposed\n"
    for bad in (head, head + '"' + "a" * 140_000):
        r = client.post("/api/log", json={"csv": bad})
        assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_the_server_makes_no_file_that_a_shared_cache_would_keep():
    # the committee paper is built in the browser from /api/packet
    ends = (".csv", ".xlsx", ".pdf", ".zip", ".png")
    assert not [r.path for r in app.routes if getattr(r, "path", "").endswith(ends)]
    assert client.post("/api/packet", json={"items": []}).headers["cache-control"] == "private, no-store"
