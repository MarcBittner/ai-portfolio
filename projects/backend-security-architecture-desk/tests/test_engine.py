from bsad import engine
from bsad.catalogue import APPS, BY_APP


def test_register_scores_and_ratings():
    rows = {r["threat"]: r for r in engine.register("withdrawal-api")}
    assert rows["TH-03"]["inherent"] == 20 and rows["TH-03"]["inherent_rating"] == "Critical"
    assert rows["TH-03"]["due_days"] == 30 and not rows["TH-03"]["covered"]
    assert rows["TH-04"]["covered"] and rows["TH-04"]["residual"] < rows["TH-04"]["inherent"]
    assert rows["TH-08"]["control_key"] == "sso_mfa"


def test_key_custody_threat_only_on_signing_service():
    ids = {r["threat"] for r in engine.register("signing-service")}
    assert "TH-02" in ids and "TH-01" not in ids and "TH-04" not in ids
    rows = {r["threat"]: r for r in engine.register("signing-service")}
    assert rows["TH-02"]["covered"] and rows["TH-07"]["inherent_rating"] == "Critical"


def test_untrusted_input_and_egress_threats():
    chain = {r["threat"] for r in engine.register("chain-indexer")}
    assert "TH-11" in chain and "TH-04" in chain
    webhooks = {r["threat"]: r for r in engine.register("partner-webhook-dispatcher")}
    assert "TH-17" in webhooks and not webhooks["TH-17"]["covered"]
    assert "TH-11" in webhooks and "TH-16" in webhooks


def test_threat_model_design_flag():
    watcher = {r["threat"] for r in engine.register("deposit-watcher")}
    indexer = {r["threat"] for r in engine.register("chain-indexer")}
    assert "TH-05" in watcher and "TH-05" not in indexer


def test_portfolio_ranks_by_open_exposure():
    p = engine.portfolio()
    assert [s["id"] for s in p][0] == "withdrawal-api"
    assert p[0]["worst"] == "Critical" and p[0]["order"] == 1
    assert [s["exposure"] for s in p] == sorted((s["exposure"] for s in p), reverse=True)


def test_architecture_has_zones_flows_and_counts():
    arch = engine.architecture()
    assert arch["counts"]["services"] == len(APPS) == 6
    assert {z["id"] for z in arch["zones"]} >= {"edge", "service", "key", "data"}
    key = next(z for z in arch["zones"] if z["id"] == "key")
    assert "Signing service" in key["services"] and "HSM / KMS" in key["systems"]
    assert any(f["to"] == "Signing service" for f in arch["flows"])


def test_decision_rules():
    rows = {r["id"]: r for r in engine.register("withdrawal-api")}
    covered = rows["withdrawal-api:TH-04"]
    open_row = rows["withdrawal-api:TH-03"]
    assert engine.validate_decision(covered, {"action": "mitigate", "note": "evidence from test run"}) == "this risk already has its control"
    assert "10 characters" in engine.validate_decision(open_row, {"action": "mitigate", "note": "short"})
    assert "approver" in engine.validate_decision(open_row, {"action": "accept", "note": "compensating control reviewed", "approver": ""})
    assert "owning team" in engine.validate_decision(open_row, {"action": "accept", "note": "compensating control reviewed", "approver": open_row["owner"]})
    assert engine.validate_decision(open_row, {"action": "accept", "note": "compensating control reviewed", "approver": "Head of Risk"}) is None


def test_status_update_counts_and_rag():
    s = engine.status_update({})
    assert s["rag"] == "Red" and s["open"] == s["gaps"] and s["closed"] == 0
    rid = "withdrawal-api:TH-03"
    s2 = engine.status_update({rid: {"action": "mitigate", "note": "policy tests in release 9"}})
    assert s2["closed"] == 1 and s2["open"] == s["gaps"] - 1
    s3 = engine.status_update({rid: {"action": "accept", "note": "compensating control reviewed", "approver": "Head of Risk"}})
    assert s3["accepted"] == 1 and s3["exposure_after"] == s3["exposure_before"]
    bad = engine.status_update({rid: {"action": "accept", "note": "no approver named"}})
    assert rid in bad["errors"] and bad["closed"] == 0


def test_status_update_unknown_risk():
    s = engine.status_update({"nope:TH-99": {"action": "mitigate", "note": "evidence long enough"}})
    assert s["errors"]["nope:TH-99"] == "unknown risk"


def test_pattern_doc_lists_controls_and_open_items():
    doc = engine.pattern_doc("deposit-watcher")
    assert "Threat model reviewed before build" in doc and "TO BUILD" in doc and "NIST 800-53" in doc
    assert "Key zone" in engine.pattern_doc("signing-service")
    assert "None. Every triggered threat" not in engine.pattern_doc("withdrawal-api")


def test_csv_has_header_and_rows():
    out = engine.register_csv("partner-webhook-dispatcher").splitlines()
    assert out[0].startswith("id,threat") and len(out) == len(engine.register("partner-webhook-dispatcher")) + 1
    assert BY_APP["partner-webhook-dispatcher"]["owner"] in out[1]
