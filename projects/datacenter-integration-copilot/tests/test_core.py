import copy

from dc_copilot.data import get_customer
from dc_copilot.diagnose import diagnose
from dc_copilot.evaluate import run
from dc_copilot.integrate import build_artifact, infer_points, validate
from dc_copilot.plan import build_plan, derive_risks


def test_clean_customer_is_ready():
    c = get_customer("harbor")
    v = validate(c, build_artifact(c))
    assert v["ready"] and not v["failing"]


def test_broken_customer_blocked_with_firewall_cause():
    c = get_customer("northfield")
    v = validate(c, build_artifact(c))
    assert not v["ready"]
    assert {f["device"] for f in v["failing"]} == {"pdu-n1", "pdu-n2", "pdu-n3", "th-n1"}
    assert all(f["cause"] == "firewall_block" for f in v["failing"])


def test_wrong_scale_is_never_ready():
    c = get_customer("harbor")
    art = build_artifact(c)
    art["devices"][2]["points"][0]["scale"] = 1.0
    v = validate(c, art)
    assert not v["ready"] and v["failing"][0]["check"] == "range"


def test_inferred_scale_for_unknown_model():
    c = get_customer("lakeside")
    dev = next(d for d in c["devices"] if d["model"] == "CHILLER-Q9")
    raw = {}
    for s in c["samples"]:
        if s["device"] == dev["id"]:
            raw.setdefault(s["point"], []).append(s["raw"])
    assert {p["scale"] for p in infer_points(dev, raw)} == {0.01}


def test_missing_samples_fail():
    c = get_customer("harbor")
    art = build_artifact(c)
    c["samples"] = [s for s in c["samples"] if s["device"] != "crac-1"]
    assert any(f["check"] == "samples" for f in validate(c, art)["failing"])


def test_dns_record_missing_is_dns_cause():
    c = get_customer("harbor")
    art = build_artifact(c)
    c2 = copy.deepcopy(c)
    c2["dns"]["records"] = {}
    assert any(f.get("cause") == "dns_failure" for f in validate(c2, art)["failing"])


def test_risks_have_sources():
    for cid in ("harbor", "northfield", "lakeside"):
        risks = derive_risks(get_customer(cid))
        assert risks and all(r["sources"] for r in risks)
    ids = {r["id"] for r in derive_risks(get_customer("northfield"))}
    assert {"path-blocked", "change-lead-time"} <= ids


def test_plan_has_owner_per_task():
    plan = build_plan(get_customer("northfield"))
    assert all(t["owner"] for t in plan["tasks"])
    assert any(t["owner"] == "customer network team" for t in plan["tasks"])


def test_diagnose_firewall_and_fix_names_the_flow():
    d = diagnose(
        "0.0 FW drop rule=default-deny 10.20.0.5 > 10.30.4.9:502/tcp\n1.0 FW drop rule=default-deny 10.20.0.5 > 10.30.4.9:502/tcp"
    )
    assert d["cause"] == "firewall_block" and "tcp/502" in d["fix"] and "10.30.4.9" in d["fix"]
    assert [e["n"] for e in d["evidence"]] == [1, 2]


def test_diagnose_layer_priority_and_abstain():
    d = diagnose(
        "0.0 DNS query a.b A > 10.20.0.2 NXDOMAIN\n0.1 FW drop x 10.20.0.5 > 10.30.4.9:502/tcp"
    )
    assert d["cause"] == "dns_failure" and "firewall_block" in d["also_seen"]
    assert diagnose("collector poll timeout")["cause"] == "inconclusive"
    assert diagnose("")["cause"] == "inconclusive"


def test_eval_gate_reproduces():
    a, b = run(), run()
    assert a == b and a["gate_pass"] and a["validator"]["false_ready"] == 0
