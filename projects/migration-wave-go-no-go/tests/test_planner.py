"""Which workloads fit the hours. The small cases are worked out by hand; the sample is checked end to end."""

import random
from datetime import timedelta

import pytest

from conftest import wl
from wavegate.assess import Fix, Requirement
from wavegate.planner import advise, solve
from wavegate.register import Register, Workload


def fix(fid, discipline, hours):
    return Fix(id=fid, discipline=discipline, hours=hours, change="", terraform="")


def need(rid, workloads, *options):
    return Requirement(id=rid, workloads=frozenset(workloads), options=list(options))


def run(reqs, fixes, capacity, workloads, **kw):
    return solve(reqs, {f.id: f for f in fixes}, capacity, [Workload(**w) for w in workloads], **kw)


def test_value_wins_when_two_workloads_want_the_same_hours():
    reqs = [need("a", ["a"], "fa"), need("b", ["b"], "fb")]
    s = run(reqs, [fix("fa", "Cloud", 6), fix("fb", "Cloud", 5)], {"Cloud": 10}, [wl("a", 100), wl("b", 300)])
    assert (s.ship, s.fixes) == ({"b"}, {"fb"})
    s = run(reqs, [fix("fa", "Cloud", 6), fix("fb", "Cloud", 5)], {"Cloud": 10}, [wl("a", 100), wl("b", 300)], must={"a"})
    assert s.ship == {"a"}


def test_a_path_may_be_cut_at_either_end_and_the_free_specialist_does_it():
    reqs = [need("p", ["a", "b"], "ingress", "grant"), need("k", ["c"], "key")]
    fixes = [fix("ingress", "Cloud", 9), fix("grant", "Identity", 3), fix("key", "Identity", 4)]
    ws = [wl("a"), wl("b"), wl("c")]
    assert run(reqs, fixes, {"Cloud": 10, "Identity": 7}, ws).fixes == {"grant", "key"}
    assert run(reqs, fixes, {"Cloud": 10, "Identity": 6}, ws).fixes == {"ingress", "key"}


def test_holding_one_workload_can_be_the_cheapest_way_to_break_a_path():
    s = run([need("p", ["a", "b"], "grant")], [fix("grant", "Identity", 3)], {"Identity": 1}, [wl("a", 100), wl("b", 900)])
    assert s.ship == {"b"} and s.fixes == set()


def test_a_dependent_workload_waits_for_what_it_needs():
    s = run([need("d", ["db"], "x")], [fix("x", "Cloud", 9)], {"Cloud": 1}, [wl("db"), wl("api", needs=["db"]), wl("job")])
    assert s.ship == {"job"}


def test_one_fix_may_serve_two_needs_and_no_option_means_no():
    s = run([need("1", ["a"], "x"), need("2", ["b"], "y", "x"), need("3", ["c"])], [fix("x", "Cloud", 5), fix("y", "Cloud", 1)], {"Cloud": 5}, [wl("a"), wl("b"), wl("c")])
    assert (s.ship, s.fixes) == ({"a", "b"}, {"x"})


def verdicts(result):
    return {w["name"]: w["now"] for w in result["workloads"]}


def test_sample_as_it_stands_and_with_the_plan(export, register):
    r = advise(export("plan"), register)
    assert {n for n, v in verdicts(r).items() if v == "go"} == {"address-book", "tracking-api", "depot-scan-ingest"}
    assert r["plan"]["hold"] == ["edi-gateway"]
    # Cloud 7 h a week for two weeks: perimeter 8 + promised control 5. Identity 4: grant 3 + key 4.
    assert {t["discipline"]: (t["used"], t["available"]) for t in r["team"]} == {"Cloud": (13, 14), "Identity": (7, 8), "Network": (0, 10), "AppSec": (4, 8), "Architecture": (6, 6)}
    edi = next(w for w in r["workloads"] if w["name"] == "edi-gateway")
    assert "12 h of Network" in edi["plan_reason"] and "10 h" in edi["plan_reason"]
    assert {"discipline": "Network", "extra": 1, "adds": ["edi-gateway"], "drops": [], "saves": 7400 * 4} in r["marginal"]


def test_a_later_date_gives_hours_and_takes_an_exception(export, register):
    later = register.model_copy(update={"cutover": register.cutover + timedelta(days=7)})
    r = advise(export("plan"), later)
    assert r["plan"]["hold"] == ["label-render"]
    costs = {d["cutover"]: d["cost"] for d in r["dates"]}
    # Planned date: edi-gateway runs four more weeks. A week later: eight wait one week, label-render four.
    assert costs["2027-01-16"] == 7400 * 4
    assert costs["2027-01-23"] == 31200 + 2400 * 4


def test_what_was_built_is_compared_with_what_was_agreed(export, register):
    first = advise(export("plan"), register)
    work = first["plan"]["work"]
    agreed = Register.model_validate(
        register.model_dump()
        | {"as_of": register.as_of + timedelta(days=9), "agreed": [{"id": w["id"], "text": w["title"], "closes": w["closes"]} for w in work]}
        | {"designs": [d.model_dump() for d in register.designs] + [w["design"] for w in work if w["design"]]}
    )
    wed = advise(export("state-wednesday"), agreed)
    states = {c["id"].split("|")[0]: c["state"] for c in wed["agreed"]}
    assert states.pop("IAM-PROJECT") == "path still open"
    assert set(states.values()) == {"confirmed"}
    held = {n for n, v in verdicts(wed).items() if v == "hold"}
    assert held == {"label-render", "address-book", "tracking-api", "edi-gateway"}
    fri = advise(export("state-friday"), agreed)
    assert {n for n, v in verdicts(fri).items() if v == "hold"} == {"edi-gateway"}


@pytest.mark.parametrize("hours", [0, 1, 3, 5, 8, 20])
def test_the_plan_always_survives_its_own_recheck(export, register, hours):
    team = [t.model_copy(update={"hours_per_week": hours}) for t in register.team]
    r = advise(export("plan"), register.model_copy(update={"team": team}))
    assert r["plan"]["verified"]
    assert all(t["used"] <= t["available"] for t in r["team"])


def test_solver_agrees_with_trying_everything():
    rng = random.Random(3)
    for _ in range(150):
        names = ["a", "b", "c", "d"]
        ws = [wl(n, rng.randint(1, 9), [names[0]] if n == "d" and rng.random() < 0.5 else []) for n in names]
        fixes = [fix(f"f{i}", rng.choice(["X", "Y"]), rng.randint(1, 6)) for i in range(5)]
        reqs = [need(str(i), rng.sample(names, rng.randint(1, 2)), *rng.sample([f.id for f in fixes], rng.randint(1, 2))) for i in range(5)]
        limit = {"X": rng.randint(0, 9), "Y": rng.randint(0, 9)}
        best = (0, 0, 0)
        for picked in range(16):
            ship = {n for i, n in enumerate(names) if picked >> i & 1}
            if any(set(w["needs"]) - ship for w in ws if w["name"] in ship):
                continue
            for chosen in range(32):
                done = [f for i, f in enumerate(fixes) if chosen >> i & 1]
                fits = all(sum(f.hours for f in done if f.discipline == d) <= limit[d] for d in limit)
                met = all({f.id for f in done} & set(r.options) for r in reqs if r.workloads <= ship)
                if fits and met:
                    best = max(best, (sum(w["weekly_cost"] for w in ws if w["name"] in ship), len(ship), -sum(f.hours for f in done)))
        got = run(reqs, fixes, limit, ws)
        spent = sum(f.hours for f in fixes if f.id in got.fixes)
        assert (sum(w["weekly_cost"] for w in ws if w["name"] in got.ship), len(got.ship), -spent) == best


def test_a_search_that_is_cut_short_does_not_call_itself_exact():
    rng = random.Random(0)
    fixes = [fix(f"f{i}", "X", rng.randint(5, 9)) for i in range(60)]
    reqs = [need(str(i), ["a"], *rng.sample([f.id for f in fixes], 6)) for i in range(60)]
    assert not run(reqs, fixes, {"X": 300}, [wl("a")]).exact
