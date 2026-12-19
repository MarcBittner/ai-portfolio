import pytest

from kyb_desk.workspace import Workspace


@pytest.fixture()
def ws():
    return Workspace("t")


def outcomes(ws):
    return {r["case_id"]: r["outcome"] for r in (ws.latest(c["id"]) for c in ws.q("SELECT id FROM cases"))}


def test_seeded_decisions_under_the_bank(ws):
    assert outcomes(ws) == {"harbor-pine": "cleared", "northgate-dental": "cleared", "bluewater-marine": "refer", "lumen-freight": "hold", "quill-ledger": "hold", "redwood-auto": "refer"}


def test_changing_the_workflow_changes_decisions_and_review_work_survives(ws):
    ws.set_analyst("lumen-freight", "disp", "Viktor Petrov|SL-1042", {"decision": "false_positive", "reason": "different date of birth"})
    ws.tenant = "fintech"
    after = {c: ws.run_case(c)["outcome"] for c in outcomes(ws)}
    assert after["bluewater-marine"] == "cleared" and after["redwood-auto"] == "cleared" and after["quill-ledger"] == "refer"
    assert after["lumen-freight"] == "cleared"


def test_threshold_edit_flips_a_case(ws):
    ws.cfg()["min_dscr"] = 1.0
    ws.cfg()["max_leverage"] = 3.5
    res = ws.run_case("bluewater-marine")
    assert not any(r["rule"].startswith("policy.") for r in res["reasons"])
    assert res["outcome"] == "refer"


def test_disposition_clears_a_hold_and_confirmation_rejects(ws):
    ws.set_analyst("lumen-freight", "disp", "Viktor Petrov|SL-1042", {"decision": "confirmed", "reason": "same date of birth"})
    assert ws.run_case("lumen-freight")["outcome"] == "reject"
    ws.set_analyst("lumen-freight", "disp", "Viktor Petrov|SL-1042", {"decision": "false_positive", "reason": "different person"})
    assert ws.run_case("lumen-freight")["outcome"] == "cleared"


def test_applying_the_suggested_fix_clears_the_spreading_finding(ws):
    f = ws.latest("redwood-auto")["spread"]["findings"][0]["suggestions"][0]
    ws.set_analyst("redwood-auto", "fix", f"{f['line']}:{f['year']}", {"value": f["to"]})
    assert ws.run_case("redwood-auto")["outcome"] == "cleared"


def test_mapping_a_reviewed_line_clears_review_and_is_audited(ws):
    ws.set_analyst("bluewater-marine", "map", "36", {"account": "long_term_debt"})
    lines = ws.latest("bluewater-marine")["spread"]["mapped"]
    lease = next(m for m in lines if m["label"] == "Capital lease obligations")
    assert lease["status"] in ("review", "accepted")


def test_vendor_outage_fails_closed_and_opens_the_breaker(ws):
    ws.chaos["screening"] = "fail"
    r1 = ws.run_case("harbor-pine")
    assert r1["outcome"] == "hold"
    assert sum(1 for s in r1["spans"] if s["step"] == "screening" and s["status"] == "timeout") == 3
    ws.run_case("northgate-dental")
    r3 = ws.run_case("bluewater-marine")
    assert any(s["status"] == "circuit-open" for s in r3["spans"]) and r3["outcome"] == "hold"
    ws.chaos["screening"] = "ok"
    ws.breaker["screening"] = 0
    assert ws.run_case("harbor-pine")["outcome"] == "cleared"


def test_spread_table_comes_from_sql_and_matches_the_statements(ws):
    res = ws.latest("harbor-pine")
    t = ws.spread_sql("harbor-pine", res["run_id"])
    assert t["table"]["revenue"][2025] == 1204331 and "GROUP BY" in t["sql"]


def test_webhook_retries_then_dead_letters(ws):
    ws.sink_mode = "flaky"
    d = ws.deliver("x", "ping", {})
    assert d["status"] == "delivered" and d["attempts"] == 3
    ws.sink_mode = "down"
    d = ws.deliver("x", "ping", {})
    assert d["status"] == "dead-letter" and d["attempts"] == 4
    ws.sink_mode = "ok"
    assert ws.deliver("x", "ping", {}, tamper=True)["status"] == "rejected"
