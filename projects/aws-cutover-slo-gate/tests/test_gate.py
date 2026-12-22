import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cutovergate import artifacts, canary, slo
from cutovergate.__main__ import main
from cutovergate.api import app
from cutovergate.services import SERVICES, STEPS

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def test_burn_rate_is_error_ratio_over_budget():
    assert slo.burn_rate(10, 10_000, 0.999) == pytest.approx(1.0)
    assert slo.burn_rate(0, 0, 0.999) == 0


def test_page_needs_both_windows():
    total = [100] * 60
    early_spike = [100] * 3 + [0] * 57
    assert slo.first_page_minute(early_spike, total, 0.999) == 5
    assert slo.window_burn(early_spike, total, 0.999, 5) == 0
    assert slo.first_page_minute([0] * 60, total, 0.999) is None


@pytest.mark.parametrize("key", ["evidence-search", "safety-alert-feed"])
def test_faulty_service_rolls_back_and_fix_passes_every_step(key):
    assert canary.run(SERVICES[key], 5)["decision"] == "ROLL_BACK"
    assert [canary.run(SERVICES[key], w, fixed=True)["decision"] for w in STEPS] == ["PROCEED"] * 4


def test_low_traffic_holds_instead_of_passing():
    result = canary.run(SERVICES["report-export"], 5)
    assert result["decision"] == "HOLD" and result["paged_at_minute"] is None


def test_trace_shows_the_cross_site_queries():
    spans = canary.run(SERVICES["evidence-search"], 5)["trace"]
    assert sum(s["where"] == "on-premises" for s in spans) == 24
    assert spans[0]["ms"] >= sum(s["ms"] for s in spans[1:])


def test_committed_rules_match_the_generator():
    assert (ROOT / "monitoring" / "slo-rules.yml").read_text() == artifacts.all_rules()


def test_terraform_allows_exactly_the_gate_steps():
    allowed = re.search(r"contains\(\[([^\]]+)\], w\)", (ROOT / "infra" / "main.tf").read_text()).group(1)
    assert [int(n) for n in allowed.split(",")] == [0, *STEPS]


def test_pipeline_exit_codes(capsys):
    assert main(["--service", "price-benchmark-api", "--weight", "5"]) == 0
    assert main(["--service", "safety-alert-feed", "--weight", "5"]) == 1
    assert "ROLL_BACK" in capsys.readouterr().out


def test_api():
    assert client.get("/health").json() == {"ok": True}
    assert "error budget" in client.get("/").text
    assert len(client.get("/api/services").json()) == len(SERVICES)
    body = {"service": "evidence-search", "weight": 5}
    assert client.post("/api/canary", json=body).json()["decision"] == "ROLL_BACK"
    assert "Blameless" in client.post("/api/postmortem", json=body).text
    assert client.post("/api/postmortem", json=body | {"fixed": True}).status_code == 409
    assert client.post("/api/canary", json=body | {"weight": 7}).status_code == 422
    assert client.post("/api/canary", json=body | {"service": "nope"}).status_code == 404
    assert 'cutover_burn_rate_1h{service="evidence-search",sli="latency"}' in client.get("/metrics").text
