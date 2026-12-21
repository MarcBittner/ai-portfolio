from sensor_platform import telemetry


def _event(device="STN-001", seq=1, ts=1_700_000_000.0, **kw):
    base = {
        "device_id": device, "seq": seq, "ts": ts, "fw": "2.4.1",
        "received_at": ts + 5.0,
        "readings": [{"metric": "co2_ppm", "value": 430.5}, {"metric": "air_temp_c", "value": 18.2}],
    }
    base.update(kw)
    return base


def test_valid_batch_stores_readings_and_rollups():
    store = telemetry.TelemetryStore()
    now = 1_700_000_100.0
    r = store.ingest([_event(seq=1), _event(seq=2, ts=1_700_000_060.0)], now=now)
    assert r["accepted_events"] == 2
    assert r["readings_stored"] == 4
    assert r["quarantined_events"] == 0
    assert store.tier_counts() == {"raw": 4, "hourly": 2, "daily": 2}
    raw = store.query("STN-001", "co2_ppm", "raw")
    assert raw["summary"]["points"] == 2
    assert raw["summary"]["avg"] == 430.5
    hourly = store.query("STN-001", "co2_ppm", "1h")
    assert hourly["summary"]["points"] == 2
    assert hourly["summary"]["buckets"] == 1
    assert hourly["series"][0]["min"] == 430.5
    assert store.fleet()["devices"][0]["site"] == "Tallgrass Plot 1"


def test_duplicate_replay_is_dropped_idempotently():
    store = telemetry.TelemetryStore()
    now = 1_700_000_100.0
    first = store.ingest([_event(seq=1)], now=now)
    replay = store.ingest([_event(seq=1)], now=now + 60)
    assert first["accepted_events"] == 1
    assert replay["accepted_events"] == 0
    assert replay["duplicate_events"] == 1
    assert store.tier_counts()["raw"] == 2


def test_transient_failure_retries_then_accepts_once():
    store = telemetry.TelemetryStore()
    r = store.ingest([_event(seq=1)], now=1_700_000_100.0, fail_attempts={0: 2})
    assert r["retries"] == 2
    assert r["accepted_events"] == 1
    assert r["quarantined_events"] == 0
    assert store.tier_counts()["raw"] == 2


def test_retries_exhausted_go_to_dlq():
    store = telemetry.TelemetryStore()
    r = store.ingest([_event(seq=1)], now=1_700_000_100.0, fail_attempts={0: 5})
    assert r["quarantined_events"] == 1
    assert r["dlq_by_reason"] == {"handler_retries_exhausted": 1}
    assert store.tier_counts()["raw"] == 0


def test_validation_reasons():
    store = telemetry.TelemetryStore()
    now = 1_700_000_100.0
    events = [
        {"device_id": "", "seq": 1, "ts": now, "readings": []},
        _event(seq=2, readings=[{"metric": "co2_ppm", "value": 999999}]),
        _event(seq=3, readings=[{"metric": "unknown_metric", "value": 1.0}]),
        _event(seq=4, ts=now - 9 * 86400, received_at=now),
        _event(seq=5, ts=now + 3600),
    ]
    r = store.ingest(events, now=now)
    assert r["quarantined_events"] == 5
    for reason in ("schema_invalid", "value_out_of_range", "too_late", "timestamp_in_future"):
        assert reason in r["dlq_by_reason"]
    assert store.tier_counts()["raw"] == 0


def test_late_event_is_accepted_and_flagged():
    store = telemetry.TelemetryStore()
    now = 1_700_000_100.0
    r = store.ingest([_event(seq=1, ts=now - 1000, received_at=now)], now=now)
    assert r["accepted_events"] == 1
    assert r["late_events"] == 1


def test_retention_preview_and_apply_drop_tiers_independently():
    store = telemetry.TelemetryStore()
    day = 86400.0
    now = 1_700_000_000.0
    events = [_event(seq=i, ts=now - i * day) for i in range(10)]
    store.ingest(events, now=now)
    preview = store.preview_retention(3, 5, 30, now=now)
    assert preview["expiring"]["raw"] == 6 * 2
    assert preview["expiring"]["hourly"] == 5 * 2
    assert preview["expiring"]["daily"] == 0
    result = store.apply_retention(3, 5, 30, now=now)
    assert result["dropped"] == {"raw": 12, "hourly": 10, "daily": 0}
    assert store.tier_counts()["raw"] == 8
    assert store.tier_counts()["hourly"] == 10
    assert store.tier_counts()["daily"] == 20
    assert store.policy == {"raw_days": 3, "hourly_days": 5, "daily_days": 30}


def test_retention_policy_validation():
    store = telemetry.TelemetryStore()
    try:
        store.preview_retention(10, 5, 30)
    except ValueError as e:
        assert "1 <= raw_days" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_simulate_traffic_counts_and_slos():
    now = 1_700_000_000.0
    events = telemetry.simulate_traffic(seed=7, now=now)
    assert len(events) == 24 * 24 * 10 + 12 + 4 + 5
    store = telemetry.TelemetryStore()
    r = store.ingest(events, now=now)
    assert r["accepted_events"] == 24 * 24 * 10 + 4
    assert r["duplicate_events"] == 12
    assert r["quarantined_events"] == 5
    assert r["late_events"] == 4
    slo = store.slo()
    by_key = {s["key"]: s for s in slo["slis"]}
    assert by_key["ingest_success"]["ok"] is True
    assert by_key["dlq_rate"]["ok"] is True
    assert by_key["freshness_p95"]["ok"] is True
    assert slo["stats"]["dlq_by_reason"]["too_late"] == 1
    assert slo["stats"]["dlq_by_reason"]["timestamp_in_future"] == 1
    assert store.fleet()["count"] == 24
    # deterministic given the same seed and clock
    assert telemetry.simulate_traffic(seed=7, now=now) == events
