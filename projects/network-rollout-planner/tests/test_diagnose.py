from rollout import data
from rollout import diagnose as dg
from rollout import planner as pl
from rollout import reqs as rq


def broken():
    c = data.get("ledgerco")
    return c["current_policy"], c["env"], rq.parse(c["requirements"])


def test_clean_plan_has_no_cause(cust):
    c, reqs = cust
    policy, env2, _ = pl.generate(c["env"], reqs)
    assert dg.diagnose(policy, env2, reqs) == []


def test_first_pass_names_the_primary_cause_first():
    policy, env, reqs = broken()
    causes = dg.diagnose(policy, env, reqs)
    codes = [c["code"] for c in causes]
    assert "ROUTE-NOT-APPROVED" in codes and "ACL-PORT-MISSING" in codes and "OVER-BROAD" in codes
    na = next(c for c in causes if c["code"] == "ROUTE-NOT-APPROVED")
    assert (na["router"], na["cidr"]) == ("az-sr1", "10.40.0.0/16") and len(na["probes"]) >= 3
    pm = next(c for c in causes if c["code"] == "ACL-PORT-MISSING")
    assert pm["port"] == 5672 and pm["rule"] == 1


def test_overlap_is_found_only_after_the_approval_cascade():
    policy, env, reqs = broken()
    fix = dg.repair(policy, env, reqs)
    rounds = [[c["code"] for c in s["causes"]] for s in fix["steps"]]
    assert "ROUTE-OVERLAP" not in rounds[0] and rounds[1] == ["ROUTE-OVERLAP"]
    assert fix["verified"] and not fix["regressions"] and fix["after"]["ready"]


def test_repair_does_not_mutate_inputs():
    policy, env, reqs = broken()
    import copy
    p0, e0 = copy.deepcopy(policy), copy.deepcopy(env)
    dg.repair(policy, env, reqs)
    assert policy == p0 and env == e0


def test_fixed_policy_removes_the_wildcard_and_fixes_the_port():
    policy, env, reqs = broken()
    fixed = dg.repair(policy, env, reqs)["policy"]
    assert all("*:*" not in r["dst"] for r in fixed["acls"])
    assert "legacy-mq:5671,5672" in fixed["acls"][1]["dst"]


def test_a_fix_that_breaks_a_passing_flow_is_not_verified(monkeypatch):
    from rollout import evaluate
    c = data.get("freightco")
    reqs = rq.parse(c["requirements"])
    policy, env, _ = pl.generate(c["env"], reqs)
    policy, env = evaluate.inject("port_missing", policy, env, reqs)
    real = dg._apply

    def evil(cause, p, e, r):
        out = real(cause, p, e, r)
        if cause["code"] == "ACL-PORT-MISSING":
            p["acls"][1]["dst"] = []
        return out

    monkeypatch.setattr(dg, "_apply", evil)
    fix = dg.repair(policy, env, reqs, max_rounds=1)
    assert fix["regressions"] and not fix["verified"]
