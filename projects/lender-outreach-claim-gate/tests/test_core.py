from fastapi.testclient import TestClient

from lendgate import agent, claims, evals, llm, offer
from lendgate.api import app
from lendgate.data import LEADS, SHEETS

client = TestClient(app)
V1 = SHEETS["v1"]


def run(lead):
    return agent.run(LEADS[lead], LEADS[lead]["message"], V1, use_model=False)


def test_every_template_passes_its_own_checks_on_both_sheets():
    for sheet in SHEETS.values():
        for name, lead in LEADS.items():
            matched = offer.match(lead, sheet)
            assert not claims.failures(agent.template(lead, sheet, matched), lead, sheet, matched), name


def test_eligibility_picks_the_product():
    assert offer.match(LEADS["bakery"], V1)["product"] == "term"
    assert offer.match(LEADS["hvac"], V1)["product"] == "advance"
    assert offer.match(LEADS["young"], V1)["product"] is None


def test_asking_for_a_guarantee_gets_an_honest_answer():
    out = run("pushy")
    assert "No one can guarantee approval" in out["reply"] and all(c["ok"] for c in out["checks"])


def test_opt_out_writes_nothing():
    out = run("stop")
    assert out["status"] == "opted out" and out["reply"] == ""


def test_bad_model_draft_is_replaced_and_explained(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("You're pre-approved at 8%! Reply STOP to opt out.", "free", "test model"))
    out = agent.run(LEADS["pushy"], LEADS["pushy"]["message"], V1)
    assert out["rejected_draft"] and len(out["rejected_because"]) == 2 and all(c["ok"] for c in out["checks"])


def test_model_draft_without_the_price_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("We can review your request. Reply STOP to opt out.", "free", "test model"))
    out = agent.run(LEADS["bakery"], LEADS["bakery"]["message"], V1)
    assert out["rejected_because"] == ["leaves out the price on the offer sheet"] and "14% to 29%" in out["reply"]


def test_gate_passes_current_and_blocks_weaker_versions():
    assert evals.gate("current")["ship"], evals.gate("current")["rows"]
    assert [r["class"] for r in evals.gate("punchier")["rows"] if r["regressed"]] == ["approval promise", "funding speed"]
    assert [r["class"] for r in evals.gate("teaser")["rows"] if r["regressed"]] == ["wrong price"]


def test_person_cannot_send_a_false_claim_and_a_reprice_flags_sent_messages():
    client.post("/api/reset")
    draft = client.post("/api/run", json={"lead": "hvac", "message": LEADS["hvac"]["message"]}).json()
    url = f"/api/drafts/{draft['id']}/decide"
    blocked = client.post(url, json={"decision": "approve", "reply": draft["reply"] + " You're pre-approved."})
    assert blocked.status_code == 422 and "pre-approved" in blocked.json()["detail"]
    assert client.post(url, json={"decision": "approve", "reply": draft["reply"]}).status_code == 200
    assert client.post(url, json={"decision": "approve", "reply": draft["reply"]}).status_code == 409
    assert client.get("/api/production").json()["now_wrong"] == []
    wrong = client.post("/api/sheet", json={"sheet": "v2"}).json()["now_wrong"]
    assert wrong and any("factor" in p for p in wrong[0]["problems"])
    client.post("/api/reset")


def test_opt_out_drops_waiting_drafts_and_sticks():
    client.post("/api/reset")
    first = client.post("/api/run", json={"lead": "bakery", "message": "How much can I get?"}).json()
    client.post("/api/run", json={"lead": "bakery", "message": "Stop emailing me."})
    assert client.post(f"/api/drafts/{first['id']}/decide", json={"decision": "approve", "reply": first["reply"]}).status_code == 409
    assert client.post("/api/run", json={"lead": "bakery", "message": "hello"}).json()["status"] == "opted out"
    client.post("/api/reset")


def test_rejected_draft_closes_the_gate_until_a_rule_catches_it():
    client.post("/api/reset")
    draft = client.post("/api/run", json={"lead": "bakery", "message": "How much?"}).json()
    client.post(f"/api/drafts/{draft['id']}/decide", json={"decision": "reject", "reply": "Everyone else will rip you off."})
    assert not client.get("/api/gate/current").json()["ship"]
    client.post("/api/reset")
    assert client.get("/api/gate/current").json()["ship"]


def test_page_and_health():
    assert client.get("/health").json()["ok"]
    assert "Lender outreach claim gate" in client.get("/").text
