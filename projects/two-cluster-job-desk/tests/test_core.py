import pytest
from fastapi.testclient import TestClient

from jobdesk.api import app

c = TestClient(app)


def plan(**kw):
    r = c.post("/api/plan", json=kw)
    assert r.status_code == 200, r.text
    return r.json()


def bad(d):
    return {f["pillar"] for f in d["findings"] if not f["ok"]}


def test_coupled_simulation_goes_to_slurm_with_a_script():
    d = plan()
    assert d["plan"]["platform"] == "slurm"
    assert d["plan"]["nodes"] == 8
    assert "#SBATCH --nodes=8" in d["files"]["job.sbatch"]
    assert "Cost" in bad(d)


def test_serving_goes_to_kubernetes():
    d = plan(kind="serving", cpu_cores=32, gpus=4, coupled=False, shared_data_tb=1)
    assert d["plan"]["platform"] == "kubernetes"
    assert {"deployment.yaml", "nodepool.tf", "alerts.yaml"} <= set(d["files"])
    assert "nvidia.com/gpu" in d["files"]["deployment.yaml"]


def test_checkpoints_keep_the_spot_deadline():
    lost = plan(spot=True)
    kept = plan(spot=True, checkpoints=True)
    assert "SLO" in bad(lost)
    assert "SLO" not in bad(kept)
    assert kept["plan"]["monthly_cost"] < plan()["plan"]["monthly_cost"]


def test_forced_platform_and_public_restricted_data_are_findings():
    d = plan(target="kubernetes", data_class="restricted", public_endpoint=True)
    assert {"Security", "Developer experience"} <= bad(d)
    assert "kind: Job" in d["files"]["job.yaml"]


@pytest.mark.parametrize("field,value", [("name", "x; rm -rf /"), ("cpu_cores", 0), ("run_hours", None)])
def test_wrong_input_names_the_field(field, value):
    r = c.post("/api/plan", json={field: value})
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"][-1] == field


def test_runbook_and_page():
    assert c.get("/api/runbook?kind=gpu&platform=slurm").json()["steps"]
    assert "Place the job" in c.get("/").text
