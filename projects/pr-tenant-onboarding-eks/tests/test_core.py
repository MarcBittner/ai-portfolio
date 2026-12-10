import pytest
import yaml
from fastapi.testclient import TestClient

from prtenant import checks, evaluate, manifests, spec
from prtenant.api import app
from prtenant.samples import SAMPLES

CLEAN = spec.draft(SAMPLES["clean"][1], {})[0]
RISKY = spec.draft(SAMPLES["risky"][1], {})[0]


def test_eval_passes():
    assert evaluate.run()["ok"]


def test_clean_request_merges_and_risky_one_does_not():
    assert checks.evaluate(CLEAN)["mergeable"]
    assert {"quota", "scan", "mtls", "network", "iam"} <= set(checks.evaluate(RISKY)["blocked_by"])


@pytest.mark.parametrize("change,expected", list(evaluate.BAD.values()))
def test_each_bad_change_blocks(change, expected):
    assert expected in checks.evaluate({**CLEAN, **change})["blocked_by"]


def test_suggested_fixes_make_the_risky_request_mergeable():
    assert checks.evaluate(checks.repair(RISKY))["mergeable"]


def test_a_tenant_that_cannot_reach_itself_fails_the_control():
    assert not checks.evaluate({**CLEAN, "allow_from": []})["mergeable"]


def test_model_cannot_invent_values():
    tenant, _, rejected = spec.draft(SAMPLES["clean"][1], {"cpu": 4000, "name": "x\"\n}"})
    assert tenant == CLEAN and len(rejected) == 2


def test_rendered_yaml_parses():
    for name, body in manifests.render(CLEAN).items():
        if name.endswith(".yaml"):
            assert all(doc["kind"] for doc in yaml.safe_load_all(body))


@pytest.mark.parametrize("bad", ["- a", "name: [", spec.dump(CLEAN).replace("harbor-health", "Bad Name")])
def test_bad_files_are_refused(bad):
    with pytest.raises(spec.SpecError):
        spec.load(bad)


def test_api_flow(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client = TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    risky = client.post("/api/draft", json={"request": SAMPLES["risky"][1]}).json()
    body = {"tenant_yaml": risky["tenant_yaml"]}
    assert not risky["mergeable"]
    assert client.post("/api/merge", json=body).status_code == 409
    assert "Cannot merge" in client.post("/api/review", json=body).json()["text"]
    fixed = client.post("/api/fix", json=body).json()
    assert fixed["mergeable"] and fixed["changed"]
    assert client.post("/api/merge", json={"tenant_yaml": fixed["tenant_yaml"]}).status_code == 200
    assert client.post("/api/check", json={"tenant_yaml": "nonsense: true"}).status_code == 422
    assert "<h1>" in client.get("/").text
