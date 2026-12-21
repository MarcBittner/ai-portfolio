import pytest
from fastapi.testclient import TestClient

from martdesk import api, domain, engine, warehouse

client = TestClient(api.app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("scn", domain.SCENARIOS, ids=lambda s: s["id"])
def test_scenario_gate_and_expectations(scn):
    res = engine.run(scn["id"], use_llm=False)
    exp = scn["expect"]
    assert res["gate"] == "pass"
    assert res["tests"]["failed_before"] == exp["tests_failed_before"]
    assert len(res["quarantined"]) == exp["quarantined"]
    assert len(res["access"]["findings_before"]) == exp["policy_findings_before"]
    assert res["cost"]["blocked"] == exp["blocked_queries"]
    assert res["tests"]["failed_after"] == 0
    assert res["access"]["findings_after"] == []
    assert res["cost"]["within_budget"]


def test_clean_run_models_tests_and_metrics():
    res = engine.run("clean", use_llm=False)
    assert res["tests"]["total"] == 13
    assert res["tests"]["failed_before"] == 0
    assert all(t["status"] == "pass" for t in res["tests"]["after"])
    rows = {m["name"]: m["rows"] for m in res["models"]}
    assert rows["stg_shelf_scans"] == 60
    assert rows["fct_shelf_scans"] == 60
    assert rows["mart_planogram_compliance"] == 20
    assert rows["mart_client_reporting"] == 4
    assert rows["mart_ops_directory"] == 4
    values = res["metrics"]["values"]
    for mid, want in domain.EXPECTED_METRICS.items():
        assert abs(float(values[mid]) - want) < 1e-6


def test_feed_drift_caught_quarantined_and_rebuilt():
    res = engine.run("feed-drift", use_llm=False)
    failed = {t["id"] for t in res["tests"]["before"] if t["status"] == "fail"}
    assert failed == {"T08", "T09", "T10"}
    assert len(res["quarantined"]) == 3
    reasons = " | ".join(q["reason"] for q in res["quarantined"])
    assert "unknown product_id P-999" in reasons
    assert "duplicate store/slot (S-102, A2)" in reasons
    assert "expected_facings must be >= 1" in reasons
    assert res["tests"]["failed_after"] == 0
    rows = {m["name"]: m["rows"] for m in res["models"]}
    assert rows["stg_planograms"] == 12
    assert rows["stg_planograms"] == rows["dim_product"] * 12 // 5  # 12 valid slots remain
    feed = next(f for f in res["feeds"]["inbound"] if f["batch_id"] == "plano-20261219-01")
    assert feed["quarantined_rows"] == 3
    assert feed["status"] == "quarantined_rows_held"
    extract = res["feeds"]["outbound"][0]
    assert "plano-20261219-01" in [b["batch_id"] for b in extract["batches"]]


def test_access_regression_caught_and_fixed():
    res = engine.run("access-regression", use_llm=False)
    codes = {f["code"] for f in res["access"]["findings_before"]}
    assert codes == {"pii_unmasked", "client_no_row_filter", "broad_table_access"}
    assert set(res["access"]["applied"]) == codes
    assert res["access"]["findings_after"] == []
    checks = {(c["role"], c["table"]): c for c in res["access"]["checks"]}
    masked = checks[("bi_analyst", "mart_ops_directory")]
    assert masked["decision"] == "allowed"
    assert "manager_email" in masked["columns_masked"]
    assert all("***@" in r["manager_email"] for r in masked["preview_rows"])
    scoped = checks[("client_reader", "mart_client_reporting")]
    assert scoped["total_rows"] == 2
    assert scoped["row_filter"] == "client_id = 'client-a'"
    assert all(r["client_id"] == "client-a" for r in scoped["preview_rows"])
    assert checks[("client_reader", "raw_postgres_shelf_scans")]["decision"] == "denied"


def test_clean_roles_have_no_findings():
    assert domain.policy_findings(domain.clean_roles()) == []


def test_cost_runaway_blocked_with_in_cap_rewrite():
    res = engine.run("cost-runaway", use_llm=False)
    cost = res["cost"]
    blocked = [q for q in cost["queries"] if q["decision"] == "block"]
    assert len(blocked) == 1 and blocked[0]["id"] == "Q-04"
    assert blocked[0]["scanned_mb"] == 900.0
    assert blocked[0]["rewrite"]["within_cap"] is True
    assert blocked[0]["rewrite"]["scanned_mb"] == 210.0
    assert cost["within_budget"] is True
    assert cost["monthly_with_guard_usd"] < cost["monthly_without_guard_usd"]
    assert cost["monthly_without_guard_usd"] > cost["budget_usd"]
    clean = engine.run("clean", use_llm=False)
    assert clean["cost"]["blocked"] == 0
    assert all(q["decision"] == "allow" for q in clean["cost"]["queries"])


def test_outbound_extract_traceability():
    res = engine.run("clean", use_llm=False)
    assert [e["client_id"] for e in res["feeds"]["outbound"]] == ["client-a", "client-b"]
    for extract in res["feeds"]["outbound"]:
        assert extract["row_count"] == 2
        assert len(extract["sha256"]) == 64
        batch_ids = [b["batch_id"] for b in extract["batches"]]
        assert "plano-20261218-01" in batch_ids
        assert "catalog-20261218-01" in batch_ids
        assert "mart_client_reporting" in [m["name"] for m in extract["models"]]
        for row in extract["rows"]:
            assert row["client_id"] == extract["client_id"]
            assert row["trace"]["scan_count"] == 15
            assert len(row["trace"]["sample_scan_ids"]) == 3
            assert row["trace"]["source_batch_ids"] == batch_ids


def test_metric_definitions_and_values():
    assert engine.validate_metric_definitions() == []
    wm = warehouse.Warehouse(False)
    try:
        values = wm.metric_values()
    finally:
        wm.close()
    for mid, want in domain.EXPECTED_METRICS.items():
        assert abs(float(values[mid]) - want) < 1e-6
    bad_sql = [m for m in domain.METRICS if not m["sql"].lstrip().upper().startswith("SELECT")]
    assert bad_sql == []


def test_parse_answer():
    out = engine.parse_answer("METRIC: open_ops_issues\nNOTE: Four issues are open.")
    assert out == {"metric": "open_ops_issues", "note": "Four issues are open."}


@pytest.mark.parametrize("question,want", domain.EXPECTED_QUESTIONS)
def test_question_routes_to_governed_metric(question, want):
    got, _ = engine.fallback_metric(question)
    assert got == want


def test_ask_without_gateway_uses_rule_match(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    ans = engine.ask("What is our planogram compliance rate?")
    assert ans["metric_id"] == "planogram_compliance_rate"
    assert ans["source_kind"] == "rule match"
    assert ans["ai"]["available"] is False
    assert float(ans["value"]) == 90.0
    assert ans["sql"] == domain.METRICS[0]["sql"]


def test_ask_valid_model_choice_is_executed(monkeypatch):
    monkeypatch.setattr(engine.llm, "chat", lambda *a, **k: {
        "text": "METRIC: open_ops_issues\nNOTE: Four operations issues are still open.",
        "tier": "free", "model": "m", "label": "l"})
    ans = engine.ask("How many ops issues are still open?")
    assert ans["metric_id"] == "open_ops_issues"
    assert ans["source_kind"] == "model"
    assert ans["ai"]["available"] is True
    assert float(ans["value"]) == 4.0


def test_ask_rejects_ungoverned_metric_from_model(monkeypatch):
    monkeypatch.setattr(engine.llm, "chat", lambda *a, **k: {
        "text": "METRIC: revenue_per_shelf_magic\nNOTE: invented.",
        "tier": "free", "model": "m", "label": "l"})
    ans = engine.ask("How many ops issues are still open?")
    assert ans["metric_id"] == "open_ops_issues"
    assert ans["rejected"] == ["revenue_per_shelf_magic"]
    assert ans["source_kind"].startswith("rule match")


def test_question_cannot_inject_sql(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    ans = engine.ask("DROP TABLE fct_shelf_scans; what is compliance?")
    assert ans["sql"] in [m["sql"] for m in domain.METRICS]
    assert ans["metric_id"] == "planogram_compliance_rate"
    wm = warehouse.Warehouse(False)
    try:
        assert wm.model_rows["fct_shelf_scans"] == 60
    finally:
        wm.close()


def test_inbound_feed_checksums_recorded():
    wm = warehouse.Warehouse(False)
    try:
        for batch in wm.registry():
            assert len(batch["checksum_sha256"]) == 64
            assert batch["row_count"] > 0
    finally:
        wm.close()


def test_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    meta = client.get("/api/meta").json()
    assert meta["scenarios"] and meta["title"] == domain.TITLE
    assert client.get("/").status_code == 200
    assert client.post("/api/run", json={"scenario": "nope"}).status_code == 404
    assert client.post("/api/ask", json={"question": "  "}).status_code == 422
    run = client.post("/api/run", json={"scenario": "feed-drift", "question": ""})
    assert run.status_code == 200
    body = run.json()
    assert body["gate"] == "pass" and body["tests"]["failed_before"] == 3
    ask = client.post("/api/ask", json={"question": "How many robot units are active?"})
    assert ask.status_code == 200
    assert ask.json()["metric_id"] == "active_robot_units"
    ev = client.get("/api/eval").json()
    assert ev["gate"] == "pass" and ev["passed"] == ev["total"]
