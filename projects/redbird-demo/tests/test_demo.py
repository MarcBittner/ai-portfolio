import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from redbird_demo import engine, fixtures, slo, targets
from redbird_demo.api import app

ROOT = Path(__file__).resolve().parents[1]


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["releases"] == 6 and r.json()["runs"] == 20


def test_pipeline_screen_seeded(client):
    o = client.get("/api/overview").json()
    assert o["mode"] == "synthetic" and o["live"] == "r-102"
    assert [r["id"] for r in o["releases"]] == ["r-101", "r-102", "r-103", "r-104", "r-105", "r-106"]
    r103 = next(r for r in o["releases"] if r["id"] == "r-103")
    assert [s["key"] for s in r103["stages"]] == ["build_image", "scan", "terraform_plan", "apply_staging", "canary", "promote"]
    assert all(s["seconds"] > 0 for s in r103["stages"])


def test_terraform_plan_view(client):
    p = client.get("/api/plan").json()
    assert p["counts"] == {"add": 2, "change": 2, "destroy": 1}
    assert p["drifted"] and {d["address"] for d in p["drift"]} == {"module.runner.aws_db_instance.state", "module.runner.aws_s3_bucket.exports"}
    assert p["blast_radius_size"] == 5 and p["resources_total"] == 7
    assert p["passed"] is True
    assert any("aws_efs_access_point" in a for a in p["destroys"])


def test_determinism_gate_blocks_diff_release(client):
    d = client.get("/api/releases/r-103/determinism").json()
    assert d["total"] == 20 and d["matching"] == 16 and not d["passed"]
    assert d["first_diff"] == {"run": "run-03", "step": "average"}
    differing = [r["run"] for r in d["runs"] if not r["match"]]
    assert differing == ["run-03", "run-07", "run-12", "run-17"]
    r = client.post("/api/releases/r-103/promote")
    assert r.status_code == 409
    b = r.json()
    assert b["blocked"] and b["gates"] == ["determinism"] and b["first_diff"] == {"run": "run-03", "step": "average"}
    assert "average" in b["message"]
    assert next(x for x in client.get("/api/overview").json()["releases"] if x["id"] == "r-103")["status"] == "blocked"
    assert client.get("/api/overview").json()["live"] == "r-102"


def test_slo_gate_blocks_exhausted_budget(client):
    assert client.get("/api/releases/r-105/determinism").json()["passed"] is True
    s = client.get("/api/releases/r-105/slo").json()
    assert not s["passed"] and s["budget_remaining"] == 0 and s["burn_rate"] == 1.6
    r = client.post("/api/releases/r-105/promote")
    assert r.status_code == 409 and r.json()["gates"] == ["slo"] and "error budget exhausted" in r.json()["message"]


def test_good_release_promotes(client):
    r = client.post("/api/releases/r-104/promote")
    assert r.status_code == 200 and r.json()["promoted"] and r.json()["replaced"] == "r-102"
    o = client.get("/api/overview").json()
    assert o["live"] == "r-104"
    assert client.post("/api/releases/r-104/promote").status_code == 409
    d = client.get("/api/releases/r-106/determinism").json()
    assert d["baseline"] == "r-104" and d["passed"]


def test_sessions_are_isolated_and_reset():
    a, b = TestClient(app), TestClient(app)
    assert a.post("/api/releases/r-106/promote").status_code == 200
    assert a.get("/api/overview").json()["live"] == "r-106"
    assert b.get("/api/overview").json()["live"] == "r-102"
    assert a.post("/api/reset").json()["live"] == "r-102"
    assert a.get("/api/overview").json()["live"] == "r-102"


def test_unknown_release(client):
    assert client.get("/api/releases/r-999/slo").status_code == 404
    assert client.post("/api/releases/r-999/promote").status_code == 404


def test_each_target_reports_per_check(client):
    t = client.get("/api/targets").json()
    by = {v["variant"]: {c["id"]: c["pass"] for c in v["checks"]} for v in t["variants"]}
    assert set(by) == {"cloud", "private-vpc", "on-prem"}
    assert all(by["cloud"].values())
    assert by["private-vpc"] == {"encryption": True, "rbac": True, "backups": True, "owner": False, "alerts": True}
    assert by["on-prem"] == {"encryption": True, "rbac": False, "backups": False, "owner": True, "alerts": False}


def test_files_come_from_the_repo(client):
    names = client.get("/api/files").json()["files"]
    assert "release.yml" in names and "cloud.tfvars" in names
    assert "determinism-gate" in client.get("/api/files/release.yml").json()["text"]
    assert client.get("/api/files/nope").status_code == 404
    assert json.loads(client.get("/api/files/plan.json").json()["text"])["terraform_version"]


def test_burn_formula_on_fixed_series():
    c = slo.compute({"total": 1_000_000, "errors": 500, "p95_ms": 700})
    assert c["error_budget"] == 0.001 and c["burn_rate"] == 0.5 and c["budget_remaining"] == 0.5 and c["passed"]
    c = slo.compute({"total": 1_000_000, "errors": 500, "p95_ms": 900})
    assert not c["passed"] and not c["latency_ok"]


def test_engine_is_repeatable_and_rounding_is_the_only_difference():
    run = fixtures.RUNS[2]
    a = engine.execute(run, {"rounding": "half_even", "workers": 4})
    assert a == engine.execute(run, {"rounding": "half_even", "workers": 4})
    assert a == engine.execute(run, {"rounding": "half_even", "workers": 16})
    b = engine.execute(run, {"rounding": "half_up", "workers": 4})
    assert [x["step"] for x, y in zip(a, b, strict=True) if x["hash"] != y["hash"]][0] == "average"


def test_tfvars_parser():
    assert targets.parse_tfvars('a = "x" # c\nb = true\nc = 7\nd = ["p", "q"]') == {"a": "x", "b": True, "c": 7, "d": ["p", "q"]}


def test_page_meets_demo_bar(client):
    html = client.get("/").text
    assert "Independent portfolio demo built for Redbird; not affiliated with Redbird and not their product." in html
    for marker in ("1. Pipeline", "2. Determinism and SLO gate", "3. Targets", "Try this", "Rules engine (no model)", "synthetic"):
        assert marker in html
    low = html.lower()
    for bad in ("fallback", "qwen", "small model", "localhost", "127.0.0.1", "un" + "splash"):
        assert bad not in low
    assert not re.search(r"<img[^>]+src=[\"']https?:", html)
    assert "logo" not in low


def test_repo_contract_files():
    walk = json.loads((ROOT / "verify-walk.json").read_text())
    assert walk["company"] == "Redbird" and walk["steps"]
    readme = (ROOT / "README.md").read_text()
    assert "Why this fits Redbird" in readme and "Technical details" in readme
    assert "Independent portfolio demo built for Redbird; not affiliated with Redbird and not their product." in readme
    assert (ROOT / "Dockerfile").exists() and (ROOT / "oracle.conf").exists()
    assert not [p for p in ROOT.rglob("*") if "logo" in p.name.lower() and ".venv" not in p.parts]
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "USER app" in dockerfile and "${PORT}" in dockerfile
    wf = (ROOT / "deploy/github-actions/release.yml").read_text()
    assert "determinism-gate" in wf and "slo-gate" in wf


def test_drift_text_never_prints_a_literal_null(client):
    p = client.get("/api/plan").json()
    tags = next(d for d in p["drift"] if d["address"].endswith("aws_s3_bucket.exports"))["diff"]["tags"]
    assert tags["live_text"] == "unset"
    for d in p["drift"]:
        for v in d["diff"].values():
            assert "null" not in v["live_text"] and "null" not in v["code_text"]


def test_drift_view_renders_the_text_fields(client):
    html = client.get("/").text
    assert "d.diff[k].live_text" in html and "JSON.stringify(d.diff" not in html


def test_plan_differs_for_live_and_candidate_release(client):
    live = client.get("/api/plan", params={"release": "r-102"}).json()
    cand = client.get("/api/plan", params={"release": "r-103"}).json()
    assert live != cand
    assert live["counts"] == {"add": 1, "change": 1, "destroy": 0}
    assert cand["counts"] == {"add": 2, "change": 2, "destroy": 1}
    assert not any("efs_access_point" in a for a in live["destroys"])
    assert any("efs_access_point" in a for a in cand["destroys"])
    assert client.get("/api/plan").json() == cand
