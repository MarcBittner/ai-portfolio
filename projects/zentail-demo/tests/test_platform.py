from __future__ import annotations

from channelhub import metrics, platform_gen


def test_percentile_nearest_rank():
    assert metrics.percentile([], 95) == 0
    assert metrics.percentile([5, 1, 3, 2, 4], 50) == 3
    assert metrics.percentile(list(range(1, 101)), 95) == 95


def test_slo_budget_math():
    lat = [100] * 198 + [20000, 20000]
    v = metrics.slo_view(lat, 0, 15000, 99.0)
    assert v["events"] == 200 and v["bad_events"] == 2
    assert v["sli_pct"] == 99.0 and v["meeting_objective"] is True
    assert v["error_budget_events"] == 2.0 and v["budget_remaining_pct"] == 0.0


def test_slo_counts_failed_publishes_as_bad_events():
    v = metrics.slo_view([100] * 99, 1, 15000, 99.0)
    assert v["bad_events"] == 1 and v["budget_remaining_pct"] == 0.0
    empty = metrics.slo_view([], 0, 15000, 99.0)
    assert empty["sli_pct"] == 100.0 and empty["budget_remaining_pct"] == 100.0


def test_generated_bundle_is_deterministic_and_complete():
    a = platform_gen.channel_worker_bundle()
    assert a == platform_gen.channel_worker_bundle()
    names = set(a["files"])
    assert "deploy/terraform/channel-worker.tf" in names
    assert "deploy/k8s/channel-worker.yaml" in names
    assert ".github/workflows/ci.yml" in names and "slo.yaml" in names
    assert 'source       = "../modules/service"' in a["files"]["deploy/terraform/channel-worker.tf"]
    assert "kind: Deployment" in a["files"]["deploy/k8s/channel-worker.yaml"]


def test_platform_endpoint_carries_live_metrics(client):
    body = client.get("/api/platform").json()
    assert body["spec"]["name"] == "channel-worker"
    m = body["metrics"]
    assert m["slo"]["events"] >= 150 and m["latency_p95_ms"] > 0
    assert 0 <= m["slo"]["budget_remaining_pct"] <= 100


def test_publishing_adds_to_the_slo_events(client):
    before = client.get("/api/queue").json()["slo"]["events"]
    client.patch("/api/products/LMP-102?wait=1", json={"qty": 15})
    after = client.get("/api/queue").json()["slo"]["events"]
    assert after == before + 4
