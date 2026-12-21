from fastapi.testclient import TestClient

from hfw.api import app
from hfw.detect import evaluate
from hfw.fleet import MINUTES, build_fleet

c = TestClient(app)
F = build_fleet()


def ids(minute):
    return {a.id for a in evaluate(F, minute)}


def test_degradation_flagged_before_threshold_breach():
    early = {a.id: a for a in evaluate(F, 45)}
    assert "web-07:ttfb_ms:drift" in early or "web-07:fpm_busy_pct:drift" in early
    assert "web-07:fpm_busy_pct:breach" not in early
    assert "web-07:fpm_busy_pct:breach" in ids(MINUTES - 1)


def test_transient_spike_does_not_alert():
    assert not any(i.startswith("web-03") for i in ids(MINUTES - 1))


def test_healthy_start_is_quiet():
    assert ids(15) == set()


def test_disk_forecast_before_full():
    a = {x.id: x for x in evaluate(F, MINUTES - 1)}["db-02:disk_pct:forecast"]
    assert a.severity == "warning" and "full in" in a.summary


def test_investigation_names_pool_exhaustion():
    r = c.get("/api/investigate", params={"alert_id": "web-07:fpm_busy_pct:breach"}).json()
    assert "PHP-FPM" in r["probable_cause"] and r["commands"] and r["status_update"].startswith("[Identified]")


def test_redis_eviction_alert_and_404():
    assert "cache-01:redis_evictions:breach" in ids(MINUTES - 1)
    assert c.get("/api/investigate", params={"alert_id": "nope"}).status_code == 404


def test_api_fleet_and_health():
    assert c.get("/health").status_code == 200
    d = c.get("/api/fleet", params={"minute": 59}).json()
    assert len(d["servers"]) == 12 and any(s["status"] == "critical" for s in d["servers"])
