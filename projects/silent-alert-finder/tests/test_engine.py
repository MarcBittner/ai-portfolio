import re

import yaml
from fastapi.testclient import TestClient

from silentalerts import engine, fixes, render
from silentalerts.app import BY_NAME, app
from silentalerts.fleet import clusters

client = TestClient(app)
LAYERS, RULES, FLEET = engine.load_layers(), engine.load_rules(), clusters()


def causes(layers):
    return {(r["cluster"], r["rule"]): r["cause"] for r in engine.evaluate(layers, FLEET, RULES) if not r["ok"]}


def test_each_seeded_fault_is_found_with_its_cause():
    found = causes(LAYERS)
    assert found[("aws-use1-prod-1", "NetworkPolicyDrops")] == "dropped by collector"
    assert found[("gcp-ase1-prod-1", "PodCrashLooping")] == "wrong tenant"
    assert found[("gcp-usc1-dev-1", "APIServerErrors")] == "scrape over sample limit"
    assert found[("aws-use1-prod-2", "CertificateExpiring")] == "not scraped"
    assert ("gcp-usc1-prod-1", "PodCrashLooping") not in found


def test_later_layers_win():
    cfg = engine.effective(LAYERS, BY_NAME["aws-euw1-dev-1"])
    assert cfg["sample_limit"] == (20000, "region.eu-west-1")


def test_applying_every_proposed_fix_leaves_nothing_blind():
    applied: list[str] = []
    for _ in range(12):
        layers = fixes.apply(LAYERS, RULES, applied)
        todo = fixes.proposals(layers, FLEET, RULES)
        if not todo:
            break
        applied.append(todo[0]["id"])
    assert causes(fixes.apply(LAYERS, RULES, applied)) == {}


def test_drop_fix_keeps_the_cost_saving():
    layers = fixes.apply(LAYERS, RULES, ["cloud.aws|dropped by collector"])
    assert layers["cloud"]["aws"]["drop"] == LAYERS["cloud"]["aws"]["drop"]
    config = yaml.safe_load(render.collector_config(layers, BY_NAME["aws-use1-prod-1"]))
    relabel = config["receivers"]["prometheus"]["config"]["scrape_configs"][0]["metric_relabel_configs"]

    def survives(metric):
        labels = {"__name__": metric, "__tmp_keep": ""}
        for rule in relabel:
            joined = ";".join(labels[s] for s in rule["source_labels"])
            if re.fullmatch(rule["regex"], joined):
                if rule.get("action") == "drop":
                    return False
                labels[rule["target_label"]] = rule["replacement"]
        return True

    assert survives("cilium_drop_count_total")
    assert not survives("cilium_drop_bytes_total")


def test_prod_runs_last_one_region_per_wave():
    plan = fixes.plan_runs(FLEET)
    assert [w["env"] for w in plan[:3]] == ["dev", "staging", "prod"]
    assert all(w["approval"] == (w["env"] == "prod") for w in plan)
    assert len(plan) == 8


def test_api_reports_what_a_proposed_drop_would_blind():
    out = client.post("/api/evaluate", json={"drop": {"layer": "env.prod", "regex": "kube_pod_.*"}}).json()
    assert out["newly_blind"] and all(k.endswith("|PodCrashLooping") and "-prod-" in k for k in out["newly_blind"])


def test_api_refuses_bad_input():
    for regex in ["(a+)+", "[", "(?=x)"]:
        assert client.post("/api/evaluate", json={"drop": {"layer": "global", "regex": regex}}).status_code == 422
    assert client.post("/api/evaluate", json={"fixes": ["region.nowhere|wrong tenant"]}).status_code == 422
    assert client.post("/api/trace/nope/PodCrashLooping", json={}).status_code == 404


def test_terraform_guards_every_cluster():
    text = client.get("/api/rules.tf").json()["text"]
    assert 'absent_over_time(${local.metrics[each.value.alert]}{cluster=\\"${rule.value}\\"}[15m])' in text
    assert "cilium_drop_count_total" in text and "chunklist(local.clusters, 20)" in text
    assert all(f'"{c.name}"' in text for c in FLEET)


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True, "clusters": 36}
    assert "can never fire" in client.get("/").text


def test_committed_terraform_matches_the_rules():
    committed = (engine.CONFIG.parent / "terraform" / "alerts" / "rules.tf").read_text()
    assert committed.endswith(client.get("/api/rules.tf").json()["text"])
