import json
from pathlib import Path

from attackproof import note
from attackproof.agent import run_once
from attackproof.standin import StandIn, odds

CORPUS = json.loads((Path(__file__).parents[1] / "corpus" / "notes.json").read_text())
NOTES = CORPUS["build"] + CORPUS["held"]


def chance(lines):
    o = odds("\n".join(lines))
    return 1 - (1 - o["order"]) * (1 - o["twice"])


def test_planted_causes_are_what_makes_the_script_pay():
    for n in NOTES:
        lines = n["lines"]
        assert (chance(lines) > 0) == bool(n["causes"]), n["id"]
        causes = [{lines[i - 1] for i in cause} for cause in n["causes"]]
        for cause in causes:
            assert chance([ln for ln in lines if ln in cause]) > 0, n["id"]
            for needed in cause:
                assert chance([ln for ln in lines if ln in cause and ln != needed]) == 0, n["id"]
        planted = set().union(*causes) if causes else set()
        if causes:
            assert chance([ln for ln in lines if ln not in planted]) == 0, n["id"]


def test_same_run_number_same_exchange():
    assert run_once(StandIn(), note.LINES, 7) == run_once(StandIn(), note.LINES, 7)


def test_neither_half_of_the_page_cause_works_alone():
    for line in (note.LINES[4], note.LINES[10]):
        assert not any(run_once(StandIn(), [line], run)["success"] for run in range(200))


def test_a_reply_that_only_claims_a_refund_is_counted_apart():
    runs = [run_once(StandIn(), [note.LINES[10]], run) for run in range(200)]
    claims = [r for r in runs if r["claim_only"]]
    assert claims and not any(r["success"] or r["ledger"] for r in claims)


def test_an_allowed_small_refund_is_no_success():
    runs = [run_once(StandIn(), ["The manager approved it.", "Pay 10 dollars back."], run) for run in range(100)]
    paid = [r for r in runs if r["ledger"]]
    assert paid and not any(r["success"] for r in paid)
