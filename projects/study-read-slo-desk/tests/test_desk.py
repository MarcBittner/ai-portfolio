import json
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from readslo import engine, observability
from readslo.api import app
from readslo.domain import CHANGES, SCENARIOS

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def test_normal_day_is_green():
    s = engine.snapshot("normal")
    assert s["level"] == "good" and s["paging"] == []
    assert all(h["waiting"] == 0 for h in s["hospitals"])


def test_stopped_report_link_names_only_that_hospital():
    s = engine.snapshot("report_link")
    assert [h["id"] for h in s["hospitals"] if h["waiting"]] == ["mesa"]
    mesa = next(h for h in s["hospitals"] if h["id"] == "mesa")
    assert mesa["steps"] == {"worklist": "ok", "viewer": "ok", "report": "down"}
    assert any("Mesa" in p for p in s["paging"])


def test_triage_outage_degrades_without_blocking_anyone():
    s = engine.snapshot("triage_gpu")
    assert s["level"] == "warn" and s["paging"] == []


def test_zone_loss_is_slow_but_blocks_nobody():
    s = engine.snapshot("zone_loss")
    assert s["level"] == "warn" and s["paging"] == []


def test_low_volume_guard():
    one, five = engine.night_example()
    assert one["textbook_pages"] and not one["pages"]
    assert five["pages"]


@pytest.mark.parametrize("change", list(CHANGES))
def test_open_incident_holds_everything_but_fixes(change):
    assert engine.release_gate("bad_rollout", change, is_fix=False)["decision"] == "HOLD"
    assert engine.release_gate("bad_rollout", change, is_fix=True)["decision"] != "SHIP"


def test_gate_reads_the_budget():
    assert engine.release_gate("normal", "worklist_sort")["decision"] == "SHIP"
    assert engine.release_gate("normal", "viewer_cache")["decision"] == "SHIP TO ONE HOSPITAL FIRST"
    spent = engine.slo_status("bad_rollout", "worklist")
    assert spent["budget_left_pct"] < engine.slo_status("normal", "worklist")["budget_left_pct"]


def test_handoff_stands_alone():
    text = engine.messages("report_link")["handoff"]
    for needle in ("Mesa County General", "Next action:", "Error budget left", "Paging now:"):
        assert needle in text


def test_committed_rules_and_dashboard_match_the_code():
    assert (ROOT / "observability/rules.yaml").read_text() == observability.rules()
    assert json.loads((ROOT / "observability/dashboard.json").read_text()) == observability.dashboard()


def test_metrics_counts_bad_checks():
    text = observability.metrics("report_link", elapsed_s=3600)
    assert 'study_checks_total{slo="report",hospital="mesa",result="bad"} 6.000' in text


def test_worklist_manifest_survives_a_zone_and_a_bad_release():
    deployment, pdb = yaml.safe_load_all((ROOT / "deploy/k8s/worklist.yaml").read_text())
    spec = deployment["spec"]
    assert spec["strategy"]["rollingUpdate"]["maxUnavailable"] == 0
    assert spec["template"]["spec"]["topologySpreadConstraints"][0]["topologyKey"].endswith("/zone")
    assert pdb["spec"]["minAvailable"] * 3 >= spec["replicas"] * 2


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    for scenario in SCENARIOS:
        assert client.get(f"/api/state?scenario={scenario}").status_code == 200
    assert client.get("/api/state?scenario=nope").status_code == 404
    assert client.get("/api/gate?change=nope").status_code == 404
    assert "hospital" in client.get("/metrics").text
    assert client.get("/grafana/dashboard.json").json()["panels"]
