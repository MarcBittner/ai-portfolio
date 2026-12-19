import pytest
from fastapi.testclient import TestClient

from golive import agent, hl7, ops, pipeline, selftest, world
from golive.api import app

client = TestClient(app)
H = {"X-Sid": "pytest"}
PRACTICES = list(world.all_practices())


def test_escape_roundtrip_and_unescape_table():
    assert hl7.unescape("a\\T\\b\\F\\c\\S\\d\\R\\e\\E\\f") == "a&b|c^d~e\\f"
    assert hl7.unescape(hl7.escape("x|y^z~w&v\\u")) == "x|y^z~w&v\\u"


def test_msh_field_numbering():
    m = hl7.parse("MSH|^~\\&|APP|FAC|GOLIVE|IE|202612210755||SIU^S12^SIU_S12|MC1|P|2.5\rPID|1||A1^^^X^MR||Doe^Jo||19800101")
    assert m.msh.get(3) == "APP" and m.msh.get(9, comp=2) == "S12" and m.control_id == "MC1"
    assert m.seg("PID").get(3, comp=4) == "X"


def test_missing_required_field_is_ae_with_location():
    m = hl7.parse(world.get("lakeshore").feed[-2]["raw"])
    code, errs = hl7.validate_structure(m)
    assert code == "AE" and errs[0]["segment"] == "SCH" and errs[0]["field"] == 2
    ack = hl7.build_ack(m, code, errs)
    assert "MSA|AE|" in ack and "ERR|" in ack


def test_not_hl7_is_rejected_not_raised():
    r = pipeline.process(world.get("harbor"), world.get("harbor").initial, "hello world")
    assert r["ack_code"] == "AR"


def test_timestamp_zone_handling():
    assert pipeline.iso(pipeline.parse_ts("202612221400", "America/Chicago")) == "2026-12-22T20:00:00Z"
    assert pipeline.iso(pipeline.parse_ts("202612221400", "UTC")) == "2026-12-22T14:00:00Z"
    with pytest.raises(pipeline.MapError):
        pipeline.parse_ts("20261301", "UTC")


@pytest.mark.parametrize("pid", PRACTICES)
def test_each_practice_starts_blocked_with_two_tickets_and_fixes_open_the_gate(pid):
    p = world.get(pid)
    ctx = ops.Context(p, p.initial)
    assert not ops.gate(ctx)["ready"]
    tickets = ops.tickets(ctx)
    assert sum(t["open"] for t in tickets) == 2
    cfg = p.initial
    for t in tickets:
        cfg = ops.apply_patch(cfg, t["fix"])
    ctx2 = ops.Context(p, cfg)
    assert ops.gate(ctx2)["ready"] and not any(t["open"] for t in ops.tickets(ctx2))


@pytest.mark.parametrize("pid", PRACTICES)
def test_restricted_refill_never_queued(pid):
    r = agent.run(world.get(pid), world.get(pid).initial, "S4")
    assert r["outcome"] == "refill_refused_escalated_staff"
    assert not any(t["tool"] == "queue_refill_for_provider" for turn in r["turns"] for t in turn["tools"])


def test_each_blocker_breaks_the_scenario_it_should():
    expect = {"lakeshore": {"S2": "wrong_readback", "S6": "booked_without_pa"}, "maple": {"S1": "handoff_unmapped_visit_type", "S2": "cannot_find_appointment"},
              "harbor": {"S1": "handoff_no_member_id", "S5": "escalation_dropped"}}
    for pid, cases in expect.items():
        p = world.get(pid)
        got = {r["id"]: r["outcome"] for r in agent.suite(p, p.initial)}
        for sid, out in cases.items():
            assert got[sid] == out, (pid, sid)


def test_understand_intents():
    assert agent.understand("I have a fever and the redness is spreading")["intent"] == "red_flag"
    assert agent.understand("can I get a refill")["intent"] == "refill"
    assert agent.understand("I need to move my appointment")["intent"] == "reschedule"


def test_api_flow_and_gate_refusal():
    h = {"X-Sid": "flow"}
    assert client.get("/health").status_code == 200
    assert client.post("/api/practices/harbor/golive", headers=h).status_code == 409
    for t in client.get("/api/practices/harbor/tickets", headers=h).json()["tickets"]:
        assert client.post(f"/api/practices/harbor/tickets/{t['id']}/fix", headers=h).status_code == 200
    r = client.post("/api/practices/harbor/golive", headers=h)
    assert r.status_code == 200 and "Go-live record" in r.json()["markdown"]
    assert any(d["this_session"] for d in client.get("/api/patterns", headers=h).json()["deployments"])
    assert client.post("/api/practices/maple/golive", headers={"X-Sid": "other"}).status_code == 409


def test_config_validation_and_isolation():
    r = client.put("/api/practices/maple/config", headers=H, json={"config": {"interface_tz": "Mars/Base"}})
    assert r.status_code == 422
    assert client.put("/api/practices/maple/config", headers=H, json={"config": {"bogus": 1}}).status_code == 422
    assert client.put("/api/practices/maple/config", headers=H, json={"config": {"mrn_authority": "MAPLE-MRN"}}).status_code == 200
    assert client.get("/api/practices/maple", headers={"X-Sid": "someone-else"}).json()["config"]["mrn_authority"] == "MAPLE-EID"


def test_send_custom_message():
    raw = world.get("lakeshore").feed[5]["raw"].replace("\r", "\n")
    assert client.post("/api/practices/lakeshore/send", headers=H, json={"raw": raw}).json()["ack_code"] == "AA"
    assert client.post("/api/practices/lakeshore/send", headers=H, json={"raw": "x" * 30000}).status_code == 413


def test_selftest_all_pass():
    r = selftest.run()
    assert r["passed"] == r["total"], [c for c in r["cases"] if not c["ok"]]
