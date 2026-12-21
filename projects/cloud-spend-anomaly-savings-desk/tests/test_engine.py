import pytest

from spend import data, engine
from spend.engine import Store


def test_two_planted_anomalies_found_with_drivers():
    found = {a["id"]: a for a in engine.detect(Store())}
    assert set(found) == {"a-inference-platform-compute", "a-data-lake-network"}
    assert found["a-inference-platform-compute"]["top_sku"] == "gpu-h100-hour"
    assert found["a-data-lake-network"]["top_sku"] == "internet-egress-gb"
    assert found["a-inference-platform-compute"]["days"] == 3
    assert found["a-data-lake-network"]["days"] == 2


def test_quiet_series_has_no_anomaly():
    s = Store()
    s.rows = [r for r in s.rows if r["SkuId"] not in ("gpu-h100-hour", "internet-egress-gb")]
    assert engine.detect(s) == []


def test_budget_states():
    st = {b["team"]: b["state"] for b in engine.budget_status(Store())}
    assert st["inference-platform"] == "over"
    assert st["ci-build"] == "ok"


def test_forecast_is_month_to_date_plus_run_rate():
    b = next(x for x in engine.budget_status(Store()) if x["team"] == "ci-build")
    assert b["forecast"] > b["mtd"]
    assert b["forecast_pct"] == pytest.approx(100 * b["forecast"] / b["budget"], abs=0.1)


def test_followup_cannot_skip_steps():
    s = Store()
    with pytest.raises(ValueError):
        engine.advance_followup(s, "a-data-lake-network", "resolved")


def test_recommendation_flow_and_realized_required():
    s = Store()
    engine.advance_rec(s, "R3", "accepted")
    engine.advance_rec(s, "R3", "implemented")
    with pytest.raises(ValueError):
        engine.advance_rec(s, "R3", "verified")
    engine.advance_rec(s, "R3", "verified", 2800)
    assert engine.savings_summary(s)["captured"] == 2800.0


def test_change_check_verdicts():
    s = Store()
    assert engine.change_check(s, "web-services", [{"sku": "cpu-general-hour", "quantity": 1}])["verdict"] == "pass"
    assert engine.change_check(s, "inference-platform", [{"sku": "gpu-h100-hour", "quantity": 8}])["verdict"] == "block"
    with pytest.raises(ValueError):
        engine.change_check(s, "web-services", [{"sku": "mystery", "quantity": 1}])


def test_validate_row():
    good = {"ChargePeriodStart": "2026-12-18", "SubAccountName": "ci-build", "ServiceName": "Compute", "SkuId": "x", "BilledCost": 1, "ChargeCategory": "Usage"}
    assert data.validate_row(good) is None
    assert "negative" in data.validate_row({**good, "BilledCost": -1})
    assert "unknown" in data.validate_row({**good, "SubAccountName": "zz"})
    assert "missing" in data.validate_row({k: v for k, v in good.items() if k != "SkuId"})
