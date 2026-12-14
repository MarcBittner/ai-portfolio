from sead import engine
from sead.catalogue import APPS, BY_APP


def test_register_scores_and_ratings():
    rows = {r["threat"]: r for r in engine.register("customer-portal")}
    assert rows["TH-01"]["inherent"] == 4 * 5 and rows["TH-01"]["inherent_rating"] == "Critical"
    assert rows["TH-01"]["due_days"] == 30 and not rows["TH-01"]["covered"]
    assert rows["TH-02"]["covered"] and rows["TH-02"]["residual"] < rows["TH-02"]["inherent"]
    assert "TH-10" not in rows


def test_triggers_follow_app_shape():
    site = {r["threat"] for r in engine.register("campaign-site")}
    assert "TH-03" not in site and "TH-07" not in site and "TH-12" not in site
    mobile = {r["threat"] for r in engine.register("claims-mobile")}
    assert "TH-12" in mobile
    api = {r["threat"] for r in engine.register("partner-api")}
    assert "TH-10" in api and "TH-07" in api


def test_portfolio_orders_by_exposure():
    p = engine.portfolio()
    assert [s["order"] for s in p] == list(range(1, len(APPS) + 1))
    assert p[0]["exposure"] >= p[-1]["exposure"]
    assert p[-1]["id"] == "campaign-site" and p[-1]["worst"] == "None"


def test_every_control_has_framework_mapping():
    for r in (row for a in APPS for row in engine.threat_model(a)):
        assert all(r["frameworks"][k] for k in ("nist", "cis", "ccm", "iso"))


def test_decision_rules():
    row = next(r for r in engine.register("customer-portal") if r["threat"] == "TH-01")
    assert engine.validate_decision(row, {"action": "mitigate", "note": "x"}) is not None
    assert engine.validate_decision(row, {"action": "mitigate", "note": "authz tests added in PR 41"}) is None
    assert "approver" in engine.validate_decision(row, {"action": "accept", "note": "business wants speed"})
    assert "owning team" in engine.validate_decision(row, {"action": "accept", "note": "business wants speed", "approver": "digital channels"})
    assert engine.validate_decision(row, {"action": "accept", "note": "business wants speed", "approver": "CISO"}) is None
    covered = next(r for r in engine.register("customer-portal") if r["covered"])
    assert engine.validate_decision(covered, {"action": "mitigate", "note": "already done here"}) is not None


def test_status_changes_with_decisions():
    base = engine.status_update({})
    assert base["rag"] == "Red" and base["closed"] == 0
    rid = "customer-portal:TH-01"
    after = engine.status_update({rid: {"action": "mitigate", "note": "object checks and tests in release 9"}})
    assert after["closed"] == 1 and after["open"] == base["open"] - 1 and after["exposure_after"] < base["exposure_before"]
    bad = engine.status_update({rid: {"action": "accept", "note": "later"}})
    assert rid in bad["errors"] and bad["open"] == base["open"]
    assert "nope:TH-99" in engine.status_update({"nope:TH-99": {"action": "mitigate", "note": "xxxxxxxxxxxx"}})["errors"]


def test_accepted_risk_still_counts_in_exposure():
    low = next(r for r in engine.register("reporting-workbench") if not r["covered"] and r["inherent_rating"] in ("Medium", "Low"))
    s = engine.status_update({low["id"]: {"action": "accept", "note": "compensating control reviewed by risk"}})
    assert s["accepted"] == 1 and s["exposure_after"] == s["exposure_before"]


def test_pattern_doc_lists_controls_and_open_items():
    doc = engine.pattern_doc("payments-batch")
    assert "Threat model reviewed before build" in doc and "TO BUILD" in doc and "NIST 800-53" in doc
    assert "None. Every triggered threat" in engine.pattern_doc("campaign-site")


def test_pentest_scope():
    assert engine.pentest_scope("partner-api")["recommended"]
    assert not engine.pentest_scope("campaign-site")["recommended"]


def test_csv_has_header_and_rows():
    out = engine.register_csv("partner-api").splitlines()
    assert out[0].startswith("id,threat") and len(out) == len(engine.register("partner-api")) + 1
    assert BY_APP["partner-api"]["owner"] in out[1]
