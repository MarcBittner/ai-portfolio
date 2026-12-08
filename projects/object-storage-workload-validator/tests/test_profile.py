from osv import profile, sizing
from osv.samples import SAMPLES


def test_units_and_bandwidth():
    p = profile.extract(SAMPLES[0]["text"])
    assert p.capacity_tb == 2000 and p.avg_object_mb == 64 and p.peak_gbps == 640 and p.growth_pct == 60
    assert {"multipart", "ranged_get", "versioning"} <= set(p.features)


def test_restore_is_not_capacity():
    p = profile.extract(SAMPLES[1]["text"])
    assert p.capacity_tb == 3000 and p.restore_tb == 200 and p.restore_hours == 48 and p.retention_days == 90
    assert sizing.size(p)["restore"]["needs_gbps"] == round(200 * 8e3 / (48 * 3600), 1)


def test_migration_detected_with_tool():
    p = profile.extract(SAMPLES[2]["text"])
    assert p.migration and "rclone" in p.tools and p.source == "another s3-compatible store"


def test_model_feature_needs_real_quote():
    text = "We store 10 TB of reports, 2 MB each, and auditors want old copies kept."
    base = profile.extract(text)
    prof, notes = profile.merge_model(base, {"features": [
        {"name": "versioning", "quote": "keep every revision"}, {"name": "versioning", "quote": "auditors want old copies"},
        {"name": "teleport", "quote": "auditors want"}, {"name": "replication", "quote": "reports, 2 MB each"}]}, text)
    assert prof.features == ["versioning"]
    assert [n["accepted"] for n in notes] == [False, True, False, False]
    assert "says nothing" in notes[3]["why"]


def test_model_pattern_never_overrides_rules():
    base = profile.extract(SAMPLES[1]["text"])
    prof, notes = profile.merge_model(base, {"pattern": "ai_training"}, SAMPLES[1]["text"])
    assert prof.pattern == "backup_recovery" and notes[0]["accepted"] is False


def test_sizing_multipart_and_listing():
    s = sizing.size(profile.extract(SAMPLES[2]["text"]))
    assert s["objects"] == int(800e6 / 13) and s["list_pages_full_inventory"] == -(-s["objects"] // 1000)
    assert s["migration"]["days"] == round(800 * 8e3 / 7 / 86400, 1)
    assert sizing.size(profile.extract(SAMPLES[0]["text"]))["multipart"] is True
