"""Expected values here are worked out by hand, not read back from the code."""
import math
import random

from sowcheck import rules, samples
from sowcheck.models import Deal, Step


def step(**kw):
    base = dict(id="s", name="Match the invoice", volume=100, minutes=6, consequence="reversible",
                access="api", labelled=500, spike_accuracy=1.0, keywords=["match"])
    return Step(**{**base, **kw})


def deal(sow, steps=None, **kw):
    base = dict(title="t", fee=10_000_000, team=3, day_cost=900, sow=sow, steps=steps or [step()])
    return Deal(**{**base, **kw})


def kinds(result, i=0):
    return {f["kind"] for f in result["lines"][i]["findings"]}


def test_labelled_cases_needed_when_the_agent_never_errs():
    # smallest n with p**n <= 0.05
    assert rules.cases_needed(0.95, 1.0) == 59
    assert rules.cases_needed(0.90, 1.0) == 29
    assert rules.cases_needed(0.99, 1.0) == 299


def test_a_target_at_or_above_the_spike_result_can_never_be_proven():
    assert rules.cases_needed(0.99, 0.97) is None
    assert rules.cases_needed(0.95, 0.95) is None
    # one expected error: 0.95**n + n * 0.05 * 0.95**(n-1) first drops to 0.05 at n = 93
    assert rules.cases_needed(0.95, 0.99) == 93


def test_autonomy_ceiling_is_set_by_the_worst_constraint():
    assert rules.ceiling(step())[0] == "act"
    assert rules.ceiling(step(consequence="irreversible"))[0] == "approve"
    assert rules.ceiling(step(access="screen"))[0] == "approve"
    assert rules.ceiling(step(access="export"))[0] == "suggest"
    assert rules.ceiling(step(access="none"))[0] == "manual"
    assert rules.ceiling(step(labelled=58))[0] == "approve"
    assert rules.ceiling(step(labelled=59))[0] == "act"
    assert rules.ceiling(step(consequence="costly", labelled=298))[0] == "approve"
    assert rules.ceiling(step(consequence="costly", labelled=299))[0] == "act"


def test_unattended_promise_on_an_irreversible_step_is_blocked_and_the_rewrite_passes():
    d = deal("The agent will match invoices without human review.", [step(consequence="irreversible")])
    line = rules.check(d)["lines"][0]
    assert line["severity"] == "blocker" and "cannot be undone" in line["findings"][0]["why"]
    assert rules.check(d.model_copy(update={"sow": line["rewrite"]}))["lines"][0]["findings"] == []


def test_a_negated_promise_is_not_flagged():
    d = deal("The agent will not release payments automatically. Savings are not guaranteed.",
             [step(consequence="irreversible")])
    assert all(not line["findings"] for line in rules.check(d)["lines"])


def test_accuracy_promise_needs_enough_labelled_cases():
    sow = "Matching will be 95% accurate."
    assert rules.check(deal(sow, [step(labelled=59)]))["lines"][0]["findings"] == []
    short = rules.check(deal(sow, [step(labelled=40)]))["lines"][0]
    assert "59" in short["findings"][0]["why"] and "40" in short["findings"][0]["why"]
    # 40 perfect cases prove 90% (needs 29) but not 93% (needs 42)
    assert "90%" in short["rewrite"]


def test_other_promise_kinds():
    d = deal("We guarantee a 40% cost reduction.\nWe will handle any exception as needed.\n"
             "The solution goes live in 1 weeks.\nThe agent integrates with all client systems.",
             [step(access="none")])
    r = rules.check(d)
    assert [kinds(r, i) for i in range(4)] == [{"guarantee"}, {"open"}, {"timeline"}, {"integration", "open"}]


def test_estimate_by_hand():
    # one API step, reversible, enough labelled cases: 5 + 2 step days, plus fixed 10+10+8+5+12 = 45
    e = rules.check(deal("x.", [step()]))["estimate"]
    assert e["likely_days"] == 52
    # 5*1.2 + 2*1.25 + 45*1.3 = 67
    assert e["buffered_days"] == 67
    assert e["cost_buffered"] == 67 * 900
    assert e["floor"] == round(67 * 900 / 0.65)
    assert e["weeks_buffered"] == 5  # ceil(67 / 15)


def test_fee_below_cost_blocks_and_fee_below_floor_warns():
    sow = "The client will label cases. Acceptance is tested on those cases."
    assert rules.check(deal(sow, fee=50_000))["verdict"] == "stop"
    assert rules.check(deal(sow, fee=70_000))["verdict"] == "fix"
    assert rules.check(deal(sow, fee=100_000))["verdict"] == "ready"


def test_samples_fail_first_and_pass_after_taking_the_advice():
    d = samples.SAMPLES["utility"]
    first = rules.check(d)
    assert first["verdict"] == "stop" and first["blockers"] >= 4
    sow = rules.apply_all(d)
    est = first["estimate"]
    fixed = d.model_copy(update={"sow": sow, "fee": est["floor"]})
    again = rules.check(fixed)
    # the wording and the price are right now, but one fixed fee still carries unproven work
    assert again["blockers"] == 0 and [f["kind"] for f in again["money"]] == ["unproven"]
    split = d.model_copy(update={"contract": "split"})
    assert rules.check(split.model_copy(update={"sow": rules.apply_all(split)}))["verdict"] == "ready"
    for sample in samples.SAMPLES.values():
        done = sample.model_copy(update={"sow": rules.apply_all(sample)})
        assert all(not line["findings"] for line in rules.check(done)["lines"])


def test_more_labelled_cases_raise_what_can_be_signed():
    d = samples.SAMPLES["utility"]
    more = d.model_copy(update={"steps": [s.model_copy(update={"labelled": 2000, "spike_accuracy": 0.995})
                                          for s in d.steps]})
    before = {s["id"]: s["ceiling"] for s in rules.check(d)["steps"]}
    after = {s["id"]: s["ceiling"] for s in rules.check(more)["steps"]}
    assert before["match"] == "approve" and after["match"] == "act"
    assert after["release"] == "approve"  # evidence never unlocks an irreversible action


def test_a_rate_or_saving_claim_is_caught_without_the_usual_trigger_words():
    d = deal("The agent will resolve 95% of invoice holds.\nThis cuts handling cost by 40%.",
             [step(consequence="irreversible")])
    r = rules.check(d)
    assert kinds(r, 0) == {"autonomy"} and kinds(r, 1) == {"guarantee"}


def test_one_phrase_is_not_counted_twice():
    d = deal("Invoices are matched without any human review.", [step(consequence="irreversible")])
    assert kinds(rules.check(d), 0) == {"autonomy"}


def test_the_safer_wording_passes_its_own_check_on_any_facts():
    rnd = random.Random(7)
    names = ["Release all payments", "Handle any exception", "Match the order", "Integrate the ledger",
             "Ensure 100% review", "Close the ticket"]
    words = ["match", "release", "order", "ledger", "ticket", "accura", "the"]
    sow = ("The agent will resolve 90% of cases.\nMatching is 99% accurate without human review.\n"
           "It integrates with all systems.\nLive in 2 weeks.\nWe ensure savings of 30%.\nWe cover any request.")
    for _ in range(150):
        steps = [step(id=f"s{i}", name=n, volume=rnd.randint(0, 3000), labelled=rnd.choice([0, 40, 300, 2000]),
                      spike_accuracy=rnd.choice([0.5, 0.9, 0.97, 1.0]), keywords=rnd.sample(words, 2),
                      access=rnd.choice(["api", "export", "screen", "none"]),
                      consequence=rnd.choice(["reversible", "costly", "irreversible"]))
                 for i, n in enumerate(rnd.sample(names, rnd.randint(1, 4)))]
        d = deal(sow, steps)
        fixed = d.model_copy(update={"sow": rules.apply_all(d)})
        flagged = [(x["text"], x["findings"]) for x in rules.check(fixed)["lines"] if x["findings"]]
        assert not flagged, (flagged, steps)


def test_cases_needed_matches_the_binomial_sum_written_out():
    for target, expected in [(0.80, 0.85), (0.90, 0.97), (0.95, 0.98), (0.99, 0.995), (0.95, 0.96)]:
        def luck(n, p=1 - target, q=expected):
            k = math.ceil((1 - q) * n - 1e-9)
            return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))

        first = next(n for n in range(1, 2000) if luck(n) <= 0.05)
        assert rules.cases_needed(target, expected) == first, (target, expected)


def test_one_fixed_fee_over_unproven_work_is_never_ready_and_splitting_it_is_the_way_out():
    sow = "The client will label cases. Acceptance is tested on those cases."
    d = deal(sow, [step(access="screen")])
    r = rules.check(d)
    assert r["verdict"] == "fix" and r["money"][0]["kind"] == "unproven"
    split = d.model_copy(update={"contract": "split", "fee": 0})
    r = rules.check(split)
    assert r["money"] == [] and r["price"] == r["estimate"]["discovery_price"] + r["estimate"]["build_cap"]
    assert [f["kind"] for f in r["document"]] == ["price"] and "cap" in r["document"][0]["add"]
    done = split.model_copy(update={"sow": r["fixed_sow"]})
    assert rules.check(done)["verdict"] == "ready"


def test_fixed_wording_never_repeats_a_sentence():
    text = rules.apply_all(samples.SAMPLES["utility"])
    found = rules.sentences(text)
    assert len(found) == len(set(found))
