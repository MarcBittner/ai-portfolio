import pytest

from rollout import data
from rollout import planner as pl
from rollout import reqs as rq


def test_generated_plan_validates_for_every_customer(cust):
    c, reqs = cust
    policy, env2, plan = pl.generate(c["env"], reqs)
    v = pl.validate(policy, env2, reqs)
    assert v["ready"] and v["passed"] == v["total"] > 0 and not v["refs"]


def test_routes_are_least_privilege(cust):
    c, reqs = cust
    _, env2, _ = pl.generate(c["env"], reqs)
    for r in env2["routers"].values():
        assert all(x.endswith("/24") for x in r["advertise"])


def test_ha_pair_gets_identical_routes():
    c = data.get("freightco")
    _, env2, plan = pl.generate(c["env"], rq.parse(c["requirements"]))
    assert env2["routers"]["aws-sr1"]["advertise"] == env2["routers"]["aws-sr2"]["advertise"] == ["10.20.5.0/24", "10.20.9.0/24"]
    assert len(plan) == 2 and any("no-source-dest-check" in x for x in plan[0]["commands"])


def test_not_ready_without_passing_checks():
    c = data.get("freightco")
    reqs = rq.parse(c["requirements"])
    policy, env2, _ = pl.generate(c["env"], reqs)
    policy["acls"].clear()
    v = pl.validate(policy, env2, reqs)
    assert not v["ready"] and v["failing"]


def test_deny_requirement_fails_when_a_wildcard_rule_exists():
    c = data.get("freightco")
    reqs = rq.parse(c["requirements"])
    policy, env2, _ = pl.generate(c["env"], reqs)
    policy["acls"].append({"action": "accept", "src": ["group:contractors"], "dst": ["*:*"]})
    bad = [r["id"] for r in pl.validate(policy, env2, reqs)["probes"] if not r["pass"]]
    assert bad and all(":5432" in b for b in bad)


def test_risks_name_sources_that_exist(cust):
    c, reqs = cust
    policy, _, _ = pl.generate(c["env"], reqs)
    risks = pl.risks(c["env"], reqs, c["current_policy"] or policy)
    assert risks
    for r in risks:
        assert r["sources"] and all(pl.source_exists(s, c["env"], reqs, c["current_policy"] or policy) for s in r["sources"])


def test_risks_are_derived_from_the_input():
    c = data.get("freightco")
    reqs = rq.parse(c["requirements"])
    ids = {r["id"] for r in pl.risks(c["env"], reqs, None)}
    assert "R-EXTERNAL-r2" in ids and "R-OPEN-n6" in ids
    reqs2 = [r for r in reqs if r["id"] != "r2"]
    assert "R-EXTERNAL-r2" not in {r["id"] for r in pl.risks(c["env"], reqs2, None)}


def test_clinic_single_router_is_flagged_and_overlap_in_ledger():
    c = data.get("clinicco")
    assert "R-SPOF-gcp-vpc" in {r["id"] for r in pl.risks(c["env"], rq.parse(c["requirements"]), None)}
    c = data.get("ledgerco")
    ids = {r["id"] for r in pl.risks(c["env"], rq.parse(c["requirements"]), c["current_policy"])}
    assert {"R-OVERLAP-az-vnet-dc", "R-WILDCARD-2", "R-BROAD-ROUTE-az-sr1"} <= ids


def test_unresolved_selector_fails_the_allow_probe():
    c = data.get("freightco")
    for n in c["env"]["nodes"]:
        n["tags"] = [t for t in n["tags"] if t != "tag:web"]
    reqs = rq.parse(c["requirements"])
    policy, env2, _ = pl.generate(c["env"], reqs)
    rows = pl.validate(policy, env2, reqs)["probes"]
    assert any(r.get("unresolved") == "tag:web" and not r["pass"] for r in rows)


@pytest.mark.parametrize("bad", ["", "allow x", "allow group:a -> db:5432-5433", "permit group:a -> db:1", "allow group:a -> db:99999999999x"])
def test_requirement_parser_rejects_bad_lines(bad):
    with pytest.raises(rq.ReqError):
        rq.parse(bad)


def test_requirement_round_trip_and_limits():
    r = rq.parse("allow group:eng -> orders-db:5432,5433 [n1]\n# comment\n")
    assert rq.render(r[0]) == "allow group:eng -> orders-db:5432,5433 [n1]"
    with pytest.raises(rq.ReqError):
        rq.parse("\n".join(["allow group:a -> h:1"] * 41))


def test_vocabulary_check():
    c = data.get("freightco")
    assert rq.check_vocab(rq.parse("allow group:eng -> orders-db:1")[0], c["env"]) is None
    assert "unknown source" in rq.check_vocab(rq.parse("allow group:zzz -> orders-db:1")[0], c["env"])
    assert "unknown destination" in rq.check_vocab(rq.parse("allow group:eng -> nothere:1")[0], c["env"])
