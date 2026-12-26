"""Every expected number here was worked out by hand; the sums are in the comments."""
import random
from datetime import date

import pytest

from fundingdesk.engine import Desk, plan
from fundingdesk.model import Inputs

TODAY = date(2026, 1, 5)
ROOM = {"security": 999, "data": 999, "ai": 999, "legal": 999, "funds": 9_999_999}


def ask(id, **kw):
    base = {"id": id, "name": f"Ask {id}", "pillar": "AI", "sponsor": "Ops", "owner": "Head of Ops", "stage": "pilot",
            "evidence": "measured", "process": "", "capability": "", "saving_pct": 0, "adoption_pct": 0,
            "cash_pct": 0, "other_cash": 0, "cash_source": "", "claimed": 0, "run_cost": 0, "cost": 0,
            "security": 0, "data": 0, "ai": 0, "legal": 0, "needs": [], "must_do": "", "exit_date": None}
    return base | kw


def inputs(*asks, **kw):
    return Inputs.model_validate({"asks": list(asks), "processes": [{"name": "Tickets", "hours": 10_000, "rate": 50}],
                                  "capacity": ROOM | kw.pop("capacity", {}), **kw})


def run(*asks, **kw):
    return plan(inputs(*asks, **kw), TODAY)


def row(p, id):
    return next(r for r in p["asks"] if r["id"] == id)


def cash(id, net, **kw):
    """An ask worth exactly `net` in its first year."""
    return ask(id, other_cash=net, **kw)


A = dict(process="Tickets", saving_pct=20, adoption_pct=50, cash_pct=40, claimed=90_000, run_cost=5_000, cost=3_000)
B = dict(process="Tickets", saving_pct=50, adoption_pct=40, cash_pct=100, claimed=100_000)


def test_one_claim_is_taken_apart():
    # 10,000 h x 20% x 50% = 1,000 h x $50 = $50,000. 40% has a cash lever: $20,000. Less 5,000 and 3,000 = 12,000.
    v = row(run(ask("A", **A)), "A")["value"]
    parts = ("hours", "claimed", "not_in_hours", "no_lever", "unproven", "twice", "stands", "net")
    assert tuple(v[k] for k in parts) == (1000, 90_000, 40_000, 30_000, 0, 0, 20_000, 12_000)


def test_no_baseline_counts_half():
    v = row(run(ask("A", **A, evidence="no_baseline")), "A")["value"]
    assert (v["unproven"], v["stands"], v["net"]) == (10_000, 10_000, 2_000)


def test_an_idea_only_risks_its_running_cost_as_often_as_it_works():
    # 25% of 20,000 = 5,000; running cost 25% of 5,000 = 1,250; pilot 3,000 -> 750.
    v = row(run(ask("A", **A, stage="idea", evidence="estimate")), "A")["value"]
    assert (v["stands"], v["run"], v["net"]) == (5_000, 1_250, 750)


def test_two_tools_on_one_process_save_from_what_is_left():
    # B first: 2,000 h = $100,000. A saves 10% of the 8,000 h left: 800 h x $50 x 40% = $16,000, not $20,000.
    p = run(ask("A", **A), ask("B", **B))
    assert row(p, "B")["value"]["stands"] == 100_000
    v = row(p, "A")["value"]
    assert [v["stands"], v["twice"], p["totals"]["stands_funded"]] == pytest.approx([16_000, 4_000, 116_000])


def test_the_same_tool_twice_on_one_process_is_merged():
    p = run(ask("A", **A, capability="answers"), ask("B", **B, capability="answers"))
    assert row(p, "B")["decision"] == "fund"
    assert (row(p, "A")["decision"], row(p, "A")["merge_into"]) == ("merge", "B")
    assert p["totals"]["stands_funded"] == 100_000


def test_one_contract_can_only_be_ended_once():
    # Measured 85,000 counts, the estimate's 25% of 85,000 = 21,250 does not count again.
    p = run(ask("A", other_cash=85_000, cash_source="Scan licence"),
            ask("B", other_cash=85_000, cash_source="Scan licence", stage="idea", evidence="estimate", must_do="x"))
    assert p["totals"]["stands_funded"] == 85_000
    assert row(p, "B")["value"]["twice"] == 21_250


KNAP = [cash("X", 100_000, security=10), cash("Y", 70_000, security=6), cash("Z", 60_000, security=6)]


def test_the_best_set_is_not_the_biggest_ask():
    p = run(*KNAP, capacity={"security": 12})
    assert p["funded"] == ["Y", "Z"]
    x = row(p, "X")
    assert x["decision"] == "hold"
    # Funding X (10 of 12 days) leaves room for neither: 130,000 - 100,000.
    assert (x["if_forced"]["loses"], x["if_forced"]["pushes_out"]) == (30_000, ["Y", "Z"])
    # At 16 days X and Y fit: 170,000.
    assert x["gets_in"] == [{"resource": "security", "extra": 4}]


def test_what_the_next_days_buy():
    # At 16 days X+Y = 170,000 against 130,000.
    r = run(*KNAP, capacity={"security": 12})["resources"][0]
    assert (r["used"], r["next_extra"], r["next_gain"], r["next_in"], r["next_out"]) == (12, 4, 40_000, ["X"], ["Z"])


def test_an_enabler_with_no_return_is_funded_for_what_needs_it():
    c = ask("C", cost=10_000, data=5, claimed=0)
    assert run(c, cash("D", 50_000, needs=["C"]))["funded"] == ["C", "D"]
    short = run(c, cash("D", 50_000, needs=["C"]), capacity={"data": 4})
    assert short["funded"] == []
    assert run(c, cash("D", 9_000, needs=["C"]))["funded"] == []


def test_not_ready_reasons():
    p = run(cash("O", 9_000, owner=""), cash("M", 9_000, evidence="estimate", exit_date="2025-12-01"),
            cash("L", 9_000, evidence="estimate", exit_date="2025-10-01"), cash("N", 9_000, needs=["O"]))
    assert [row(p, i)["decision"] for i in "OMLN"] == ["hold", "hold", "stop", "hold"]
    assert "owner" in row(p, "O")["why"]
    assert "35 days" in row(p, "M")["why"]
    assert "96 days" in row(p, "L")["why"]
    assert "Ask O" in row(p, "N")["why"]


def test_stop_when_it_cannot_pay_even_if_every_number_is_right():
    lic = ask("S", stage="live", process="Tickets", saving_pct=10, adoption_pct=100, cash_pct=0, claimed=50_000,
              run_cost=20_000)
    assert row(run(lic), "S")["decision"] == "stop"
    # 1,000 h x $50 = 50,000. Counting half of freed time gives 25,000 against 20,000.
    assert row(run(lic, policy={"freed_time": 50}), "S")["decision"] == "fund"


def test_must_do_goes_first_and_an_override_shows_its_price():
    m = ask("M", must_do="Audit finding", security=6, cost=1_000)
    assert run(*KNAP, m, capacity={"security": 12})["funded"] == ["Y", "M"]
    o = run(*KNAP, capacity={"security": 12}, force=["X"])
    assert (o["funded"], o["override"]["costs"], o["override"]["pushed_out"]) == (["X"], 30_000, ["Y", "Z"])


def test_when_nothing_fits_it_says_by_how_much_and_how_to_recover():
    m = ask("M", must_do="Audit finding", security=6)
    p = run(*KNAP, m, capacity={"security": 12}, force=["X"])
    assert p["status"] == "no_fit"
    assert p["funded"] == []
    assert p["shortages"] == [{"resource": "security", "short": 4}]
    assert p["let_go"] == ["X"]
    assert run(*KNAP, m, capacity={"security": 16}, force=["X"])["status"] == "ok"


def test_an_ask_you_need_but_kept_out_is_named():
    p = run(ask("C", cost=1), cash("D", 5, needs=["C"]), force=["D"], out=["C"])
    assert p["status"] == "no_fit" and "Ask C" in p["conflict"]


def test_recorded_decisions_are_compared_and_promises_can_be_kept():
    # Recorded at 12 days: Y+Z. At 10 days the best is X (100,000) and breaks both. Keeping one keeps Y: 70,000.
    then = inputs(*KNAP, capacity={"security": 12})
    first = plan(then, TODAY)
    rec = {"inputs": then.model_dump(mode="json", exclude={"recorded"}),
           "decisions": {r["id"]: r["decision"] for r in first["asks"]}}
    s = run(*KNAP, capacity={"security": 10}, recorded=rec)["since"]
    assert s["causes"] == ["Security review: 12 to 10 days"]
    assert s["overshoot"] == [{"resource": "security", "short": 2}]
    assert s["broken"] == ["Y", "Z"]
    assert (s["fewest"]["broken"], s["fewest"]["keep"], s["fewest"]["costs"]) == (["Z"], ["Y"], 30_000)
    assert run(*KNAP, capacity={"security": 12}, recorded=rec)["since"]["causes"] == []


def test_going_down_the_list_by_claim():
    p = run(cash("X", 100_000, security=10, claimed=900_000), *KNAP[1:], capacity={"security": 12})
    assert (p["by_claim"]["funded"], p["by_claim"]["net"]) == (["X"], 100_000)


def test_range_of_the_estimate_weight_that_gives_the_same_plan():
    # An idea worth 40,000 if true for a 10,000 pilot: pays above 25%. Step 5, so from 30 to 100.
    p = run(ask("I", stage="idea", evidence="estimate", other_cash=40_000, cost=10_000), policy={"estimate": 50})
    assert p["same_plan_for_estimate"] == [30, 100]


@pytest.mark.parametrize("seed", range(25))
def test_fast_search_agrees_with_adding_up_each_set(seed):
    """The search scores sets in one sweep; the page explains them ask by ask. Both must give the same money."""
    r = random.Random(seed)
    asks = [ask(f"R{i}", process=r.choice(["Tickets", ""]), capability=r.choice(["", "a", "b"]),
                stage="pilot", evidence=r.choice(["measured", "no_baseline", "estimate"]),
                saving_pct=r.randint(0, 60), adoption_pct=r.randint(0, 100), cash_pct=r.randint(0, 100),
                other_cash=r.choice([0, 30_000, 90_000]), cash_source=r.choice(["", "K", "L"]),
                run_cost=r.randint(0, 30_000), cost=r.randint(0, 30_000), security=r.randint(0, 9),
                needs=[f"R{r.randrange(i)}"] if i and r.random() < .3 else []) for i in range(6)]
    d = Desk(inputs(*asks, capacity={"security": 20}), TODAY)
    for s in range(64):
        ids = [i for i in range(6) if s >> i & 1]
        assert abs(sum(v["net"] for v in d.explain(ids).values()) - d.value[s] / 100) < 0.05
    best = max(d.value[s] for s in range(64) if d.allowed(s) and d.load(s)["security"] <= 20)
    assert d.value[d.best()] == best


def test_a_saving_two_asks_both_promise_is_named_as_an_overlap():
    p = run(ask("A", other_cash=85_000, cash_source="Scan licence", cost=1_000),
            ask("B", other_cash=80_000, cash_source="Scan licence", cost=9_000))
    assert p["funded"] == ["A"]
    assert "Ask A" in row(p, "B")["why"] and "Scan licence" in row(p, "B")["why"]


def test_your_own_choices_are_named_among_the_causes():
    then = inputs(*KNAP, capacity={"security": 12}, force=["Z"])
    rec = {"inputs": then.model_dump(mode="json", exclude={"recorded"}), "decisions": {"Y": "fund", "Z": "fund"}}
    s = run(*KNAP, capacity={"security": 12}, force=["X"], recorded=rec)["since"]
    assert s["causes"] == ["put in by you: Ask X", "no longer put in by you: Ask Z"]


def test_a_stop_says_that_the_time_is_real_but_no_cash_comes_of_it():
    lic = ask("S", stage="live", process="Tickets", saving_pct=10, adoption_pct=100, claimed=50_000, run_cost=20_000)
    # 1,000 h x $50 = $50,000 of time is freed; none of it leaves the budget.
    assert "$50,000 of freed time has no cash lever" in row(run(lic), "S")["why"]
