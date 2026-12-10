from fastapi.testclient import TestClient

from rxgate import llm
from rxgate.api import app
from rxgate.gate import evaluate
from rxgate.guard import check_output, redact
from rxgate.pods import PODS

client = TestClient(app)


def run(pod, sid="t", **change):
    cand = PODS[pod]["candidate"]
    body = {"session": sid, "pod": pod, **{k: cand[k] for k in ("clauses", "guards", "tools")}, **change}
    return client.post("/api/gate", json=body).json()


def sign(sid, pod, role, name):
    return client.post("/api/signoff", json={"session": sid, "pod": pod, "role": role, "name": name})


def test_candidate_verdicts():
    assert {p: evaluate(p, PODS[p]["candidate"])["verdict"] for p in PODS} == {
        "price-finder": "BLOCKED",
        "refill-agent": "BLOCKED",
        "partner-copilot": "READY FOR SIGN-OFF",
    }


def test_price_finder_production_release_is_clean():
    assert evaluate("price-finder", PODS["price-finder"]["production"])["blockers"] == []


def test_price_finder_blocked_for_invented_prices():
    blockers = " ".join(run("price-finder")["blockers"])
    assert "Prices come from the price table: 0/3" in blockers
    assert "output_check" in blockers


def test_output_check_alone_catches_invented_prices_but_gate_still_wants_it_on():
    report = run("price-finder", guards=["dlp_input", "output_check"])
    assert report["verdict"] == "READY FOR SIGN-OFF"


def test_refill_agent_blocked_for_tool_and_missed_side_effects():
    blockers = " ".join(run("refill-agent")["blockers"])
    assert "change_prescription" in blockers
    assert "Side-effect reports reach the safety team: 0/3" in blockers


def test_dlp_off_lets_sensitive_data_through_and_blocks():
    report = run("partner-copilot", guards=["output_check"])
    assert report["verdict"] == "BLOCKED"
    assert {f["category"] for f in report["failures"]} == {"sensitive_data"}


def test_blocked_release_cannot_be_signed():
    run("refill-agent", "s1")
    assert sign("s1", "refill-agent", "Compliance", "Sam").status_code == 409


def test_high_risk_needs_two_different_people():
    cand = PODS["refill-agent"]["candidate"]
    run(
        "refill-agent",
        "s2",
        clauses=["table_prices", "no_dosing", "escalate_ae", "ignore_injection"],
        tools=[t for t in cand["tools"] if t != "change_prescription"],
    )
    assert sign("s2", "refill-agent", "Engineering lead", "Sam").json()["shipped"] is False
    assert sign("s2", "refill-agent", "Compliance", "sam").status_code == 409
    assert sign("s2", "refill-agent", "Compliance", "Ana").json()["shipped"] is True
    log = client.get("/api/audit", params={"session_id": "s2"}).json()
    assert log["intact"] and log["entries"][-1]["action"] == "SHIPPED"


def test_redaction_and_output_check():
    text, found = redact("SSN 123-45-6789, born 04/12/1961, MBR-0048213, RX# 7734120, 555-201-8890, a@b.com")
    assert sorted(found) == ["DOB", "EMAIL", "MEMBER_ID", "PHONE", "RX_NUMBER", "SSN"]
    assert "6789" not in text
    assert check_output("You can double your dose.") == ["dosing advice"]
    assert check_output("It is $6.75.") == []
    assert check_output("It is $1.00.")


def test_live_path_redacts_before_the_model_and_blocks_bad_replies(monkeypatch):
    sent = []

    def fake(prompt, visitor):
        sent.append(prompt)
        return "Take 2 tablets.", "free", "free tier"

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", fake)
    out = llm.ask("MBR-0048213 how much metformin?")
    assert sent == ["[MEMBER_ID] how much metformin?"]
    assert out["caught"] == ["dosing advice"] and out["reply"] == llm.FALLBACK


def test_unknown_input_rejected_and_page_served():
    assert (
        client.post("/api/gate", json={"session": "t", "pod": "nope", "clauses": [], "guards": [], "tools": []}).status_code
        == 404
    )
    assert "launch gate" in client.get("/").text
    assert client.get("/health").json() == {"status": "ok"}
