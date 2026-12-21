import pytest

from igld import gate, graphql, pipeline, sim


def test_hardened_clean_balances():
    r = pipeline.run("clean", "hardened")
    assert r["reconciliation"]["balanced"] and not r["dlq"]


def test_duplicates_naive_double_posts_hardened_dedupes():
    assert pipeline.run("duplicates", "naive")["reconciliation"]["duplicate_orders_in_erp"] == 2
    h = pipeline.run("duplicates", "hardened")
    assert h["reconciliation"]["balanced"]
    assert sum(1 for line in h["log"] if line["outcome"] == "skipped") == 3


def test_out_of_order_held_then_released():
    n = pipeline.run("out-of-order", "naive")["reconciliation"]
    assert n["shipments_in_tms"] == 7
    assert pipeline.run("out-of-order", "hardened")["reconciliation"]["balanced"]


def test_tampered_event_dead_lettered_only_when_hardened():
    h = pipeline.run("tampered", "hardened")
    assert h["dlq"][0]["reason"] == "signature mismatch"
    assert pipeline.run("tampered", "naive")["reconciliation"]["orders_in_erp"] == 10


def test_schema_drift_dead_letters_missing_field():
    h = pipeline.run("schema-drift", "hardened")
    assert {d["reason"] for d in h["dlq"]} >= {"missing required field"}
    assert h["reconciliation"]["orders_in_erp"] == 8


def test_outage_retries_with_retry_after_and_recovers():
    h = pipeline.run("erp-outage", "hardened")
    assert h["reconciliation"]["balanced"]
    assert h["virtual_wait_ms"] == 200 + 400 + 2000
    assert pipeline.run("erp-outage", "naive")["reconciliation"]["orders_in_erp"] == 7


@pytest.mark.parametrize("case,ok", [("okta-saml-ok", True), ("saml-cert-expired", False),
                                      ("entra-oauth-ok", True), ("oauth-missing-scope", False)])
def test_identity(case, ok):
    assert gate.identity(case)["ok"] is ok


def test_gate_go_and_no_go():
    assert gate.decide("distributor", "duplicates", "hardened", "okta-saml-ok")["decision"] == "GO"
    bad = gate.decide("retailer", "tampered", "naive", "oauth-missing-scope")
    assert bad["decision"] == "NO-GO" and len(bad["blockers"]) == 3


def test_graphql_fields_and_errors():
    assert graphql.execute("{ orders(first: 2) { id qty } }")["data"]["orders"][1] == {"id": "ORD-1001", "qty": 2}
    assert "Cannot query field ssn" in graphql.execute("{ orders { ssn } }")["errors"][0]["message"]
    assert "errors" in graphql.execute("mutation { x }")


def test_signature_roundtrip():
    e = sim.events("clean")[0]
    assert e["sig"] == sim.sign(f"{e['id']}|{e['order']}|{e['seq']}|{e['type']}")
