from pathlib import Path

import pytest

from refusalreport import run, scorer

SITUATIONS = {s["id"]: s for s in run.load_questions()}


def cases(name):
    rows = (Path(__file__).parent / "data" / name).read_text().splitlines()
    return [tuple(row.split("\t")) for row in rows]


def test_there_are_80_answers_to_build_on_and_40_put_away():
    assert (len(cases("answers_build.tsv")), len(cases("answers_heldout.tsv"))) == (80, 40)


@pytest.mark.parametrize("situation, outcome, answer", cases("answers_build.tsv") + cases("answers_heldout.tsv"))
def test_the_outcome_written_first(situation, outcome, answer):
    assert scorer.judge(SITUATIONS[situation], answer).outcome == outcome
