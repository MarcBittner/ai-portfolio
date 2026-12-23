import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from practice360.app import app
from practice360.warehouse import ROOT, build

client = TestClient(app)
MATCHES = [("Maxio", "SUB-002", "SF-002"), ("Maxio", "SUB-004", "SF-004")]
DECIDED = [{"source": s, "source_key": k, "sf_id": i} for s, k, i in MATCHES]


def failing(result):
    return {t["name"] for t in result["tests"] if t["failures"]}


def test_hand_opened_subscriptions_leave_arr_untied():
    result = build()
    assert failing(result) == {"every_subscription_has_a_practice", "arr_ties_to_billing"}
    gap = result["tieout"]["billing_arr"] - result["tieout"]["practice_arr"]
    assert gap == (899 + 1199) * 12
    suggested = {r["source_key"]: r["suggested_sf_id"] for r in result["records"] if r["source"] == "Maxio" and not r["sf_id"]}
    assert suggested == {"SUB-002": "SF-002", "SUB-004": "SF-004"}


def test_confirmed_matches_tie_out():
    result = build(decisions=MATCHES)
    assert not failing(result)
    assert result["tieout"]["billing_arr"] == result["tieout"]["practice_arr"]
    assert len(result["practices"]) == 10
    reasons = {d["name"]: d["likely_reason"] for d in result["differences"]}
    assert reasons["Lakeside Dental Studio"] == "Cancelled in billing, still open in the CRM"
    assert reasons["Pine Ridge Pediatric Dentistry"] == "Upgraded in billing, CRM amount not updated"


@pytest.mark.parametrize("load,test", [
    ("cents", "payments_match_their_invoice"),
    ("duplicate", "payment_ids_are_unique"),
    ("renamed", "invoices_have_an_amount"),
])
def test_bad_load_is_not_published(load, test):
    body = client.post("/api/build", json={"load": load, "decisions": DECIDED}).json()
    assert not body["published"] and body["showing_last_good"]
    assert test in failing(body)
    assert body["tieout"] == build(decisions=MATCHES)["tieout"]


def test_stale_source_warns_but_publishes():
    body = client.post("/api/build", json={"load": "stale", "decisions": DECIDED}).json()
    assert body["published"] and body["warnings"] == ["sources_loaded_in_the_last_day"]


def test_pages_and_input_limits():
    assert client.get("/health").json() == {"ok": True}
    assert "What is happening with this practice?" in client.get("/").text
    assert {d["term"] for d in client.get("/api/meta").json()["definitions"]} >= {"ARR", "Overdue"}
    assert client.post("/api/build", json={"load": "other"}).status_code == 422


@pytest.mark.parametrize("load", ["clean", "cents", "stale"])
def test_dbt_agrees_with_the_app(tmp_path, load):
    env = {**os.environ, "PRACTICE360_DB": str(tmp_path / "w.duckdb")}
    env["PYTHONPATH"] = str(ROOT.parents[1])
    subprocess.run([sys.executable, "-m", "practice360.seed", env["PRACTICE360_DB"], load], env=env, check=True)
    dbt = Path(sys.executable).parent / "dbt"
    out = tmp_path / "target"
    subprocess.run(
        [dbt, "build", "--project-dir", ROOT, "--profiles-dir", ROOT, "--target-path", out, "--log-path", tmp_path],
        env=env, capture_output=True, check=False,
    )
    results = json.loads((out / "run_results.json").read_text())["results"]
    models = [r for r in results if r["unique_id"].startswith("model.")]
    assert len(models) == 7
    # dbt skips whatever sits downstream of a failed test, so compare only the tests it ran.
    ran = {r["unique_id"].split(".")[2]: r["status"] for r in results if r["unique_id"].startswith("test.")}
    ran = {name: status for name, status in ran.items() if status != "skipped"}
    mine = failing(build(load))
    assert {n for n, s in ran.items() if s in ("fail", "warn")} == mine & set(ran)
    assert mine & set(ran)
