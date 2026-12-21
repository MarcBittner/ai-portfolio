from edgevoice import apisurface, fleet, packaging, trust


def _diff(name):
    return apisurface.diff(apisurface.BASE, apisurface.CANDIDATES[name]["build"]())


def test_additive_minor_passes():
    r = _diff("additive")
    assert r["pass"] and r["required_bump"] == "minor"


def test_breaking_change_under_minor_number_is_blocked():
    r = _diff("sneaky")
    assert not r["pass"] and r["required_bump"] == "major" and r["declared_bump"] == "minor"
    wheres = {c["where"] for c in r["changes"]}
    assert "Engine.start_stream(codec)" in wheres and "error STREAM_OVERRUN" in wheres


def test_removal_needs_prior_deprecation():
    assert _diff("major")["pass"]
    r = _diff("early")
    assert not r["pass"] and "deprecation" in r["message"]


def test_lifecycle_rejects_wrong_order_without_changing_state():
    steps = apisurface.run_session(["start", "init", "bogus", "start"])
    assert [s["code"] for s in steps] == ["BAD_STATE", "OK", "BAD_ARGUMENT", "OK"]
    assert steps[2]["state"] == "ready"


def test_build_is_byte_reproducible_and_unpinned_step_is_caught():
    for t in packaging.TARGETS:
        assert packaging.reproducibility(t, False)["identical"]
    assert not packaging.reproducibility("linux-aarch64", True)["identical"]


def test_targets_build_different_packages():
    assert len({packaging.build(t)["sha256"] for t in packaging.TARGETS}) == len(packaging.TARGETS)


def test_backend_falls_back_to_cpu():
    r = packaging.pick_backend("android-arm64-v8a", ["cpu-neon"])
    assert r["backend"] == "cpu-neon" and r["fell_back"]
    assert packaging.pick_backend("linux-x86_64", ["npu-rknn"])["backend"] is None


def _lic(device="HH-001", days=100):
    return trust.issue_license(trust.activation_request(device, "n"), ["asr"], 400 + days)


def test_license_checks():
    assert trust.check_license(_lic(), "HH-001", 400, 400)["ok"]
    assert trust.check_license(_lic(), "HH-002", 400, 400)["code"] == "LICENSE_INVALID"
    assert trust.check_license(_lic(days=5), "HH-001", 410, 400)["code"] == "LICENSE_EXPIRED"
    assert trust.check_license(_lic(), "HH-001", 390, 400)["code"] == "LICENSE_INVALID"
    forged = _lic()
    forged["doc"]["not_after_day"] += 1000
    assert not trust.check_license(forged, "HH-001", 400, 400)["ok"]


def test_pack_checks():
    p = trust.make_pack("m", "model", 3, b"abc")
    assert trust.apply_pack(p, {"m": 2}, "1.4.0")["ok"]
    assert trust.apply_pack(p, {"m": 3}, "1.4.0")["code"] == "ROLLBACK"
    assert trust.apply_pack(trust.make_pack("m", "model", 3, b"abc", "2.0.0"), {}, "1.4.0")["code"] == "SDK_TOO_OLD"
    p["manifest"] = trust.sign(p["manifest"]["doc"], trust.ROGUE)
    assert trust.apply_pack(p, {}, "1.4.0")["code"] == "SIGNATURE"


def test_bad_wave_holds_the_rest_and_good_update_reaches_devices():
    bad = fleet.rollout("tampered")
    assert bad["halted"] and bad["installed"] == 0 and bad["held"] == 9
    good = fleet.rollout("good")
    assert good["installed"] == 11 and not good["halted"]


def test_health_flags_each_fault():
    by = {d["id"]: d["alerts"] for d in fleet.health()}
    assert by["HH-004"] == ["LICENSE_EXPIRED"] and by["HH-007"] == ["LICENSE_INVALID"] and by["HH-010"] == ["THERMAL"]
