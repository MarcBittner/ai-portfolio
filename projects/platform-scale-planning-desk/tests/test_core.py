import pytest

from scaledesk import capacity as cap
from scaledesk import evaluate as ev
from scaledesk import headcount as hc
from scaledesk import llm
from scaledesk import uptime as up
from scaledesk import vendors as vd


def test_months_to_limit_known_value():
    assert cap.months_to_limit(100, 200, 100, 1.0) == pytest.approx(1.0)
    assert cap.months_to_limit(100, 200, 0, 1.0) is None


def test_surge_makes_the_database_fix_late():
    rows = {r["id"]: r for r in cap.rows(14)}
    assert rows["pg_iops"]["status"] == "late" and rows["pg_iops"]["slack_months"] < 0
    assert all(r["status"] == "safe" for r in cap.rows(0))


def test_overlapping_windows_merge():
    assert up._merge([(0, 60, 1.0), (30, 90, 0.3)]) == pytest.approx(69.0)
    assert up._merge([]) == 0.0


def test_uptime_flags_the_breached_service():
    sv = {s["service"]: s for s in up.services()}
    assert sv["applications-api"]["status"] == "breached" and sv["scheduling"]["status"] == "ok"
    p = up.process()
    assert p["customer_detected"] == 4 and "INC-406" in p["support_lag_over_30"]


def test_vendor_levers_and_margin():
    p = vd.project(8)
    assert p["gm_after_levers"] > p["gm_later"]
    dd = vd.vendor(8, "datadog")
    assert dd["later"] > dd["now"] and dd["lever_usd"] == sum(lv["usd"] for lv in dd["levers"])
    assert vd.vendor(8, "nope") is None


def test_hiring_triggers():
    steady = hc.plan(4)
    assert steady["hires"] and steady["hires"][0]["role"] == "Engineering manager"
    fast = {h["role"] for h in hc.plan(8)["hires"]}
    assert {"Database administrator", "Engineering manager"} <= fast


def test_checker_accepts_template_rejects_inventions():
    fs = hc.facts(8)
    assert llm.check_cited(hc.template(8), fs) == ""
    assert llm.check_cited("Demand is 12 engineer-weeks [F3].", fs)
    assert llm.check_cited("No citation here.", fs)
    assert llm.check_cited("Unknown [F9].", fs)


def test_eval_gate_passes():
    r = ev.run()
    assert r["gate"] == "PASS", [i for i in r["invariants"] + r["checker"] if not i.get("ok", i.get("rejected"))]
