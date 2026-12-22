import json
import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from layerdesk.app import PRESETS, app
from layerdesk.fleet import BASE_LAYERS, clusters, effective
from layerdesk.plan import BadChange, plan
from layerdesk.render import alert_rules, collector, tfvars

client = TestClient(app)
ROOT = Path(__file__).parent.parent


def preset(pid):
    p = next(p for p in PRESETS if p["id"] == pid)
    return plan(BASE_LAYERS, p["layer"], p["key"], p["value"])


def stack(result, name):
    return next(s for s in result["stacks"] if s["name"] == name)


def test_fleet_size_and_layer_precedence():
    assert len(clusters()) == 24
    c = next(c for c in clusters() if c["name"] == "aws-use1-prod-c")
    assert effective(BASE_LAYERS, c)["nodes.min"] == (8, "cluster:aws-use1-prod-c")


def test_bigger_nodes_replace_prod_pools_except_overrides():
    result = preset("bigger")
    assert result["summary"] == {"stacks": 24, "touched": 14, "replaced": 14, "blocked": 0, "overridden": 2}
    assert stack(result, "gcp-usc1-prod-b")["kept"]["layer"] == "cluster:gcp-usc1-prod-b"


def test_dropping_a_scrape_job_blocks_every_stack_that_loses_it():
    result = preset("scrape")
    assert result["summary"]["blocked"] == 23
    assert "CiliumPacketDrops would go blind" in result["stacks"][0]["findings"][0]["text"]
    # the cluster with its own scrape list keeps cilium
    assert stack(result, "aws-apse1-prod-a")["action"] == "overridden"


def test_minor_version_skip_is_blocked():
    result = plan(BASE_LAYERS, "global", "kubernetes.version", "1.33")
    assert result["summary"]["blocked"] == 23


@pytest.mark.parametrize("layer,key,value", [("global", "nodes.min", "x"), ("global", "nope", "1"),
                                              ("moon", "nodes.min", "3"), ("global", "obs.scrape", "made-up")])
def test_bad_changes_are_rejected(layer, key, value):
    with pytest.raises(BadChange):
        plan(BASE_LAYERS, layer, key, value)


def test_waves_go_dev_staging_prod_and_prod_needs_approval():
    run = client.post("/api/runs", json={"layer": "global", "key": "alerts.cert_days", "value": "30"}).json()
    url = f"/api/runs/{run['id']}/advance"
    assert run["next"] == "dev"
    assert client.post(url).json()["next"] == "staging"
    assert client.post(url).json()["next"] == "prod"
    assert client.post(url).status_code == 409
    assert client.post(url + "?approve=true").json()["next"] is None


def test_blocked_wave_cannot_be_applied():
    run = client.post("/api/runs", json={"layer": "global", "key": "kubernetes.version", "value": "1.33"}).json()
    assert client.post(f"/api/runs/{run['id']}/advance").status_code == 409


def test_generated_files_parse_and_match_terraform_variables():
    for c in clusters():
        eff = effective(BASE_LAYERS, c)
        declared = set(re.findall(r'^variable "(\w+)"', (ROOT / "terraform" / c["cloud"] / "variables.tf").read_text(),
                                  re.MULTILINE))
        assert set(json.loads(tfvars(c, eff))) <= declared
        assert len(yaml.safe_load(alert_rules(c, eff))["groups"][0]["rules"]) == 6
        assert yaml.safe_load(collector(c, eff))["service"]["pipelines"]["metrics"]


def test_cluster_view_shows_the_diff_for_a_run():
    run = client.post("/api/runs", json={"layer": "environment:prod", "key": "nodes.size",
                                         "value": "standard-16"}).json()
    body = client.get(f"/api/clusters/aws-use1-prod-a?run_id={run['id']}").json()
    assert "+  \"machine_type\": \"m6i.4xlarge\"," in body["files"]["stack.tfvars.json"]["diff"]
    assert client.get("/api/clusters/nope").status_code == 404
    assert client.get("/health").json() == {"ok": True}
