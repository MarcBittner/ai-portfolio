import pytest

from gpu_npi import baseline, data, evaluate, fleet, qualify


@pytest.fixture(scope="module")
def base():
    return baseline.learn(data.golden())


def by_id(res):
    return {r["id"]: r for r in res["gpus"]}


def test_baseline_is_learned_from_golden_units(base):
    m = base["metrics"]["tflops"]
    assert 605 < m["median"] < 618 and m["lo"] < m["median"] and m["hi"] is None
    assert base["metrics"]["ecc_corr"]["lo"] is None and base["metrics"]["ecc_corr"]["hi"] > 2


def test_golden_must_share_firmware():
    g = data.golden()
    g[0]["fw"] = "other"
    with pytest.raises(AssertionError):
        baseline.learn(g)


def test_lot_a_classes_match_key(base):
    rows = by_id(qualify.qualify(data.lot("lot-a"), base))
    want = {"g03": "stale_firmware", "g07": "silicon_perf", "g11": "thermal", "g15": "memory",
            "g19": "unstable"}
    for gid, cls in want.items():
        assert rows[gid]["class"] == cls
    assert rows["g09"]["disposition"] == "PASS" and rows["g21"]["disposition"] == "PASS"


def test_thermal_shortfall_not_double_counted(base):
    r = by_id(qualify.qualify(data.lot("lot-a"), base))["g11"]
    assert r["class"] == "thermal" and any("not counted separately" in e for e in r["evidence"])


def test_lot_a_holds_and_systemic_firmware(base):
    res = qualify.qualify(data.lot("lot-a"), base)
    assert res["verdict"] == "ACCEPT_WITH_HOLDS"
    assert res["counts"] == {"PASS": 17, "REFLASH": 3, "RETEST": 2, "FAIL": 2}
    assert res["systemic"][0]["kind"] == "stale_firmware" and res["systemic"][0]["gpus"] == ["g03", "g04", "g05"]


def test_lot_b_rejected_as_a_lot(base):
    res = qualify.qualify(data.lot("lot-b"), base)
    assert res["verdict"] == "REJECT_LOT"
    s = [x for x in res["systemic"] if x["kind"] == "rack_concentration"]
    assert s and s[0]["racks"] == ["r2"] and len(s[0]["gpus"]) == 6


def test_clean_lot_is_accepted(base):
    lot = data.random_lot(0)
    lot["gpus"] = [g for g in data.lot("lot-a")["gpus"] if g["id"] not in data.LOTS["lot-a"]["faults"]]
    res = qualify.qualify(lot, base)
    assert res["verdict"] == "ACCEPT" and res["counts"]["PASS"] == len(lot["gpus"])


def test_uncorrectable_ecc_always_fails(base):
    g = data.lot("lot-a")["gpus"][1]
    g["ecc_uncorr"] = 1
    r = qualify.judge(g, base)
    assert r["class"] == "memory" and r["disposition"] == "FAIL"


def test_fleet_flags_only_seeded_gpus(base):
    sc = fleet.scan(data.fleet(), base)
    flagged = {r["id"]: r["state"] for r in sc["gpus"] if r["state"] != "healthy"}
    assert flagged == {"p23": "degraded", "p31": "failing"}
    assert sc["counts"]["healthy"] == 38


def test_trend_fires_before_floor(base):
    p23 = {r["id"]: r for r in fleet.scan(data.fleet(), base)["gpus"]}["p23"]
    assert p23["first_flag_day"] < p23["level_flag_day"]


def test_noisy_decoy_is_not_a_trend(base):
    fl = data.fleet()
    p12 = next(g for g in fl["gpus"] if g["id"] == "p12")
    assert all(fleet.state_at(p12, d, base)["state"] == "healthy" for d in range(fl["days"]))


def test_eval_gates_hold():
    res = evaluate.run()
    assert res["all_gates_hold"], res["gates"]
    assert res["misses"][0]["result"] == "PASS"
