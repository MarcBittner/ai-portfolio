import json

import pytest
from fastapi.testclient import TestClient

from querygate import gate
from querygate.api import app
from querygate.samples import SAMPLES, build

client = TestClient(app)


def areas(result, level="block"):
    return sorted({f["area"] for f in result["findings"] if f["level"] == level})


def test_rushed_change_is_blocked_for_each_fault():
    r = gate.review(build(**SAMPLES["rush"]["args"]))
    assert r["verdict"] == "blocked"
    assert areas(r) == ["Capacity", "Exposure", "Least privilege", "Secrets"]
    assert areas(r, "warn") == ["Observability"]


def test_paved_road_passes():
    assert gate.review(build())["verdict"] == "pass"


def test_capacity_follows_the_peak():
    def at(peak):
        return gate.review(build(ceiling=24), peak=peak)

    assert at(60)["capacity"][0]["needed_tasks"] == 12
    assert at(100)["verdict"] == "warnings"
    assert at(160)["verdict"] == "blocked"


def test_pool_exhaustion_and_replaced_database_block():
    r = gate.review(build(**SAMPLES["scale"]["args"]))
    assert areas(r) == ["Capacity", "Data safety"]
    assert r["connections"] == 600


def test_removed_database_needs_no_alarm():
    plan = {"resource_changes": [{"address": "aws_db_instance.a", "type": "aws_db_instance", "change": {"actions": ["delete"], "after": None}}]}
    assert [f["area"] for f in gate.review(plan)["findings"]] == ["Data safety"]


def test_page_action_checks_a_plan_and_names_a_bad_field():
    plan = client.get("/api/samples").json()["rush"]["plan"]
    assert client.post("/api/check", content=json.dumps(plan)).json()["verdict"] == "blocked"
    assert "resource_changes" in client.post("/api/check", content="{}").json()["detail"]
    assert "not valid JSON" in client.post("/api/check", content="[" * 100_000).json()["detail"]
    assert client.post("/api/check?peak=0", content="{}").json()["detail"][0]["loc"][-1] == "peak"


@pytest.mark.parametrize("bad", [[1], {"resource_changes": [3]}, {"resource_changes": [{"address": "a", "type": "aws_iam_policy", "change": {"actions": ["create"], "after": {"policy": "[]"}}}]}])
def test_odd_shapes_are_refused_not_crashed(bad):
    with pytest.raises(gate.BadPlan):
        gate.review(bad)


def test_pipeline_exit_code(tmp_path, capsys):
    for name, code in (("rush", 1), ("paved", 0)):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(build(**SAMPLES[name]["args"])))
        assert gate.main([str(path)]) == code
    assert gate.main([str(tmp_path / "missing.json")]) == 2
    assert "Merge blocked" in capsys.readouterr().out
