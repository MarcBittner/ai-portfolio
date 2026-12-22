from fastapi.testclient import TestClient

from pd_review import data, metrics
from pd_review.api import REPORT, app

client = TestClient(app)


def test_protected_attribute_is_never_a_feature():
    assert all("group" not in m["features"] for m in REPORT["models"].values())


def test_cashflow_challenger_beats_champion_out_of_time_and_passes_the_gate():
    g = client.get("/api/gate/challenger_cashflow").json()
    assert g["decision"] == "PROMOTE TO SHADOW", g["checks"]


def test_zip_challenger_is_held_for_disparate_impact():
    g = client.get("/api/gate/challenger_zip").json()
    assert g["decision"] == "HOLD"
    assert any("Fair lending" in f for f in g["failed"]), g["checks"]


def test_score_declines_a_stressed_applicant_with_reason_codes():
    r = client.post("/api/score", json={"bureau_score": 560, "dti": 0.6, "revolving_util": 0.95, "avg_balance": 60, "nsf_90d": 4}).json()
    assert r["challenger_cashflow"]["decision"] == "decline"
    assert r["challenger_cashflow"]["reason_codes"]


def test_thin_file_applicant_is_scored_on_cash_flow():
    good = client.post("/api/score", json={"avg_balance": 3000, "nsf_90d": 0, "income_volatility": 0.05}).json()
    bad = client.post("/api/score", json={"avg_balance": 60, "nsf_90d": 4, "income_volatility": 0.45}).json()
    assert good["challenger_cashflow"]["pd_pct"] < bad["challenger_cashflow"]["pd_pct"]
    assert good["champion"]["pd_pct"] == bad["champion"]["pd_pct"]


def test_psi_is_zero_for_identical_samples_and_large_for_a_shift():
    x = data.generate(n=2000)["dti"]
    assert metrics.psi(x, x) == 0
    assert metrics.psi(x, x + 0.15) > 0.25


def test_vintage_sql_covers_every_loan_and_champion_is_refused_as_a_challenger():
    assert sum(r["loans"] for r in REPORT["vintages"]) == REPORT["loans"]
    assert client.get("/api/gate/champion").status_code == 404
