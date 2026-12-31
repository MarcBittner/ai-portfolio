from fastapi.testclient import TestClient

from platformdesk.main import app
from platformdesk.model import Discovery, design, size_one

client = TestClient(app)


def choice(r, area):
    return next(x["choice"] for x in r["decisions"] if x["area"] == area)


def test_design_endpoint_follows_the_answers():
    base = client.get("/api/defaults").json()
    open_site = client.post("/api/design", json=base).json()
    closed = client.post("/api/design", json=base | {"air_gapped": True, "untrusted_tenants": True}).json()
    assert choice(open_site, "Where it runs").startswith("AWS")
    assert "no outbound path" in choice(closed, "Where it runs")
    assert choice(closed, "Tenant isolation").startswith("Cluster per trust class")
    assert sum(p["low"] for p in closed["roadmap"]) > sum(p["low"] for p in open_site["roadmap"])
    assert "registry.internal/" in closed["files"]["vllm-deployment.yaml"]
    assert set(open_site["files"]) == {"executive-readout.md", "reference-architecture.md", "lab-plan.md",
                                       "vllm-deployment.yaml", "gateway-config.yaml"}


def test_lab_figure_changes_gpu_count_and_narrows_estimate():
    slow, fast = design(Discovery(h100_lab_tps=100)), design(Discovery(h100_lab_tps=2000))
    assert slow["best"]["gpus"] > fast["best"]["gpus"]
    spread = lambda r: sum(p["high"] - p["low"] for p in r["roadmap"])
    assert spread(design(Discovery(h100_lab_tps=400))) < spread(design(Discovery()))


def test_weights_larger_than_a_node_use_pipeline_parallel():
    r = size_one(Discovery(model="large-moe-400b", precision="fp16"), "L40S")
    assert r["pipeline_parallel"] > 1 and r["tensor_parallel"] == 8


def test_every_extreme_answer_gets_an_answer_not_an_error():
    for extra in ({"prompt_tokens": 200000, "model": "large-moe-400b", "precision": "fp16", "prefix_reuse": 0},
                  {"peak_rps": 2000}, {"model": "small-8b", "peak_rps": 0.1}):
        assert client.post("/api/design", json=Discovery().model_dump() | extra).status_code == 200
    assert client.post("/api/design", json={"peak_rps": -1}).status_code == 422
