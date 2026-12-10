from datetime import date

from intakematch import draft, evaluate, match, screen
from intakematch.data import AS_OF, GUIDED

TODAY = date.fromisoformat(AS_OF)


def run(story):
    steps = {k: f(story, TODAY) for k, f in screen.STEPS.items()}
    return steps, screen.verdict(steps)[0]


def test_guided_cases_reach_their_verdicts():
    got = {k: run(v["story"])[1] for k, v in GUIDED.items()}
    assert got == {"appeal": "match", "gaps": "need_info", "working": "decline", "crisis": "call_now"}


def test_appeal_deadline_rolls_off_the_weekend():
    d = run(GUIDED["appeal"]["story"])[0]["deadline"]
    assert (d["due"], d["days_left"], d["status"]) == ("2026-12-24", 14, "urgent")


def test_eval_gate_passes_and_reports_its_miss():
    r = evaluate.run()
    assert all(r["gate"].values())
    assert len(r["misses"]) == 1


def test_matcher_gate_blocks_v2_and_passes_v3():
    v2, v3 = match.gate("v2"), match.gate("v3")
    assert not v2["ship"] and v2["candidate"]["over_capacity"] > 0
    assert v3["ship"]


def test_full_firm_is_never_suggested():
    top = match.rank("CA", "appeal", "spine", "v1")[0]
    assert not top["blocked"] and top["open_slots"] > 0


def test_checker_rejects_promises_invented_numbers_and_missing_date():
    base = draft.facts("match", "", "December 24, 2026", "Harbor Disability Law")
    problems = draft.check(draft.BAD_REPLY, "match", "December 24, 2026", "Harbor Disability Law", base)
    assert len(problems) == 4
    assert draft.check(draft.template(base), "match", "December 24, 2026", "Harbor Disability Law", base) == []


def test_evidence_quote_does_not_stop_at_dr():
    quote = run(GUIDED["appeal"]["story"])[0]["medical"]["evidence"]
    assert quote.startswith("My doctor, Dr. Alvarez") and quote.endswith("August.")
