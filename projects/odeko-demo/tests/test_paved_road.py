import pytest
import yaml
from fastapi.testclient import TestClient

from odeko_paved_road import generate, parser, pipeline, restore, rush, slo
from odeko_paved_road.api import app
from odeko_paved_road.presets import DEFAULT_PROMPT, PRESETS

client = TestClient(app)
EXPECTED = {
    "README.md", "Dockerfile", "k8s/deployment.yaml", "k8s/hpa.yaml", "k8s/serviceaccount.yaml",
    "argocd/app-of-apps.yaml", "argocd/apps/dev.yaml", "argocd/apps/staging.yaml",
    "argocd/apps/prod.yaml", "terraform/main.tf", ".github/workflows/deploy.yml", "slo.yaml",
}


def repo(prompt=DEFAULT_PROMPT, hpa_max=3):
    r = client.post("/api/generate", json={"description": prompt, "hpa_max": hpa_max})
    assert r.status_code == 200
    return r.json()


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_order_sync_emits_all_files_including_hpa_and_slo():
    d = repo()
    assert set(d["files"]) == EXPECTED
    assert d["spec"]["name"] == "order-sync"
    assert d["spec"]["language"] == "go"
    assert d["spec"]["db"] and d["spec"]["queue"]
    assert d["routing"] == {"parser": "Rules engine (no model)", "model_call": False}
    assert "maxReplicas: 3" in d["files"]["k8s/hpa.yaml"]
    assert "objective_pct: 99.9" in d["files"]["slo.yaml"]


def test_generated_yaml_parses_and_terraform_has_required_modules():
    files = repo()["files"]
    for path, body in files.items():
        if path.endswith((".yaml", ".yml")):
            assert list(yaml.safe_load_all(body)), path
    tf = files["terraform/main.tf"]
    for needle in ('module "vpc"', 'module "eks"', "rds", "iam-role-for-service-accounts-eks",
                   "aws_sqs_queue"):
        assert needle in tf


def test_generation_is_deterministic():
    assert repo()["files"] == repo()["files"]


@pytest.mark.parametrize("preset", list(PRESETS))
def test_presets_parse_to_their_seed(preset):
    p = PRESETS[preset]
    d = repo(p["description"])
    assert d["spec"]["name"] == p["name"]
    assert d["spec"]["language"] == p["language"]
    assert d["spec"]["http"] is p["http"]
    assert d["spec"]["db"] is p["db"]
    assert d["spec"]["cache"] is p["cache"]
    assert set(d["files"]) == EXPECTED


def test_worker_has_no_service_or_probes():
    k8s = repo(PRESETS["delivery-routes"]["description"])["files"]["k8s/deployment.yaml"]
    assert "kind: Service" not in k8s and "readinessProbe" not in k8s


def test_normalize_clamps_untrusted_fields():
    s = parser.normalize({"name": "Bad Name!!", "language": "cobol", "objective": 12})
    assert s["name"] == "bad-name" and s["language"] == "python" and s["objective"] == 99.9


def test_model_is_not_called_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    spec, routing = parser.parse(DEFAULT_PROMPT, use_model=True)
    assert routing["model_call"] is False and spec["name"] == "order-sync"


def test_burn_calc_matches_formula_on_fixed_series():
    series = [(100_000, 100), (100_000, 300), (100_000, 0), (100_000, 600)]
    assert slo.error_ratio(series) == pytest.approx(0.0025)
    assert slo.budget(99.9) == pytest.approx(0.001)
    assert slo.burn_rate(series, 99.9) == pytest.approx(2.5)
    assert slo.burn_rate([(1_000_000, 500)], 99.9) == pytest.approx(0.5)
    assert slo.budget_minutes(99.9) == 43.2


def test_rush_hpa3_pages_then_regenerate_with_10_stays_under_1():
    low = client.post("/api/rush", json={"files": repo(hpa_max=3)["files"]}).json()
    assert low["hpa_max"] == 3 and low["burn_rate"] > 1 and low["paged"] is True
    high = client.post("/api/rush", json={"files": repo(hpa_max=10)["files"]}).json()
    assert high["hpa_max"] == 10 and high["burn_rate"] < 1 and high["paged"] is False
    assert high["simulated"] is True


def test_rush_reads_the_generated_files_not_a_constant():
    files = repo(hpa_max=3)["files"]
    files["k8s/hpa.yaml"] = files["k8s/hpa.yaml"].replace("maxReplicas: 3", "maxReplicas: 10")
    assert rush.replay(files)["burn_rate"] < 1


def test_rush_rejects_malformed_repo():
    r = client.post("/api/rush", json={"files": {"k8s/hpa.yaml": "x: [", "slo.yaml": "a: 1"}})
    assert r.status_code == 422


def test_prod_tile_degrades_when_burn_exceeds_1():
    spec, _ = parser.parse(DEFAULT_PROMPT)
    spec["hpa_max"] = 3
    ok = pipeline.view(spec)
    bad = pipeline.view(spec, burn=59.0)
    assert [t["env"] for t in ok["tiles"]] == ["dev", "staging", "prod"]
    assert all(t["health"] == "Healthy" and t["sync"] == "Synced" for t in ok["tiles"])
    assert [t["health"] for t in bad["tiles"]] == ["Healthy", "Healthy", "Degraded"]
    assert [s["stage"] for s in ok["stages"]] == ["build", "scan", "push", "plan", "argo sync"]
    assert "Plan: " in ok["plan"] and "to add, 0 to change, 0 to destroy" in ok["plan"]


def test_pipeline_endpoint():
    r = client.post("/api/pipeline", json={"description": DEFAULT_PROMPT, "hpa_max": 3})
    assert r.status_code == 200 and r.json()["simulated"] is True


def test_restore_drill_pass_and_fail_on_oversized():
    ok = client.post("/api/restore-drill", json={"snapshot": "seeded"}).json()
    assert ok["result"] == "pass" and ok["restore_minutes"] <= ok["target_minutes"]
    bad = client.post("/api/restore-drill", json={"snapshot": "oversized"}).json()
    assert bad["result"] == "fail" and bad["restore_minutes"] > bad["target_minutes"]
    assert restore.drill()["simulated"] is True
    assert client.post("/api/restore-drill", json={"snapshot": "x"}).status_code == 422


def test_pr_diff_for_one_file_and_all():
    files = repo()["files"]
    one = client.post("/api/pr-diff", json={"files": files, "path": "slo.yaml"}).json()["diff"]
    assert "+++ b/slo.yaml" in one and "+objective_pct: 99.9" in one and "Dockerfile" not in one
    all_ = client.post("/api/pr-diff", json={"files": files}).json()["diff"]
    assert all("+++ b/" + p in all_ for p in files)
    assert client.post("/api/pr-diff", json={"files": files, "path": "nope"}).status_code == 404


def test_presets_endpoint_and_index_page():
    d = client.get("/api/presets").json()
    assert d["default_prompt"] == DEFAULT_PROMPT and len(d["presets"]) == 3
    page = client.get("/")
    assert page.status_code == 200
    html = page.text
    assert "Template engine + model parser" in html
    assert "simulated run" in html
    assert "Independent portfolio demo built for Odeko; not affiliated with Odeko" in html
    for banned in ("fallback", "qwen", "small model", "localhost", "127.0.0.1", "unsplas" + "h"):
        assert banned not in html.lower()


def test_generate_module_is_pure():
    s, _ = parser.parse(DEFAULT_PROMPT)
    assert generate.generate(s) == generate.generate(dict(s))


def test_footer_is_in_flow_and_toast_clears_it():
    html = client.get("/").text
    footer_css = next(x for x in html.splitlines() if x.startswith("footer{"))
    assert "position:fixed" not in footer_css
    toast_css = next(x for x in html.splitlines() if x.startswith("#toast{"))
    assert "bottom:16px" in toast_css


def test_raise_hpa_button_exists_and_walk_covers_it():
    import json
    import pathlib

    assert 'id="raise"' in client.get("/").text
    walk = pathlib.Path(__file__).parents[1] / "verify-walk.json"
    steps = json.loads(walk.read_text())["steps"]
    sels = [s["selector"] for s in steps if s["kind"] == "action"]
    first, hpa = "[data-file='k8s/deployment.yaml']", "[data-file='k8s/hpa.yaml']"
    assert sels.index(first) < sels.index(hpa)
    assert sels.index("#rush") < sels.index("#raise")
