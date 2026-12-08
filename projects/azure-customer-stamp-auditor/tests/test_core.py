from stamp_auditor import checks, drill, evaluate, explain, fleet, onboard


def _rules(d):
    f = fleet.Fleet(**d)
    return {(x["rule"], x["customer"]) for x in checks.check_fleet(f)}


def test_sample_fleet_planted_findings():
    r = _rules(fleet.sample_fleet())
    assert ("P1", "Alder Health") in r and ("P2", "Alder Health") in r and ("O1", "Alder Health") in r
    assert ("A1", "Birch Medical") in r
    assert ("I3", "Birch Medical") in r and ("I3", "Cedar Care") in r
    assert ("N1", "Cedar Care") in r
    assert ("I2", "Alder Health") in r and ("I2", "Dune Hospitals") in r
    assert {"D1", "D4", "D5", "D6"} <= {x for x, c in r if c == "Dune Hospitals"}
    assert not [x for x, c in r if c == "Elm Health"]


def test_onboard_gets_next_disjoint_block_and_is_clean():
    f = fleet.Fleet(**fleet.sample_fleet())
    out = onboard.onboard(f, "Fir Clinics", "eastus2")
    assert out["isolated"] and out["findings"] == []
    assert out["stamp"]["vnet_cidr"] == "10.20.16.0/22"
    assert out["stamp"]["subscription"] == "sub-1006"
    assert 'vnet_cidr               = "10.20.16.0/22"' in out["terraform"]


def test_onboard_rejects_duplicate_and_bad_region():
    f = fleet.Fleet(**fleet.sample_fleet())
    for name, region in (("alder health", "eastus2"), ("New One", "mars1"), ("x", "eastus2")):
        try:
            onboard.onboard(f, name, region)
        except onboard.OnboardError:
            continue
        raise AssertionError(name)


def test_drill_numbers_and_automation():
    f = fleet.Fleet(**fleet.sample_fleet())
    d = {s.customer: drill.run(s) for s in f.stamps}
    assert d["Dune Hospitals"]["rto_min"] == 190 and d["Dune Hospitals"]["verdict"] == "fail"
    assert d["Dune Hospitals"]["automation"]["plan_min_after"] == 135
    assert not d["Dune Hospitals"]["automation"]["fits"]
    assert d["Elm Health"]["verdict"] == "pass" and d["Elm Health"]["rto_min"] == 115


def test_explain_validator_rejects_new_numbers():
    facts = "lag 45 min against 15 min"
    assert explain.valid("It lags 45 min versus 15 min.", facts)
    assert not explain.valid("It lags 45 min versus 99 min.", facts)


def test_eval_gate():
    r = evaluate.run()
    assert r["gate"], r
