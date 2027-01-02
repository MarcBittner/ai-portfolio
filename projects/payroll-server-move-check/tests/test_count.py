"""The figures on the page are reproduced from their seed, so they cannot go stale."""

import json

from paymove import count
from paymove.check import Env


def test_the_recorded_count_is_what_the_check_still_does(tmp_path):
    recorded = json.loads(count.RECORDED.read_text())
    env = Env(tmp_path / "env", seed=recorded["seed"])
    try:
        counted = count.run(recorded["seed"], env)
    finally:
        env.close()
    assert {k: v for k, v in counted.items() if k != "cases"} == {
        k: v for k, v in recorded.items() if k not in ("cases", "rules_commit")}
    assert [(c["number"], c["outcome"]) for c in counted["cases"]] == [
        (c["number"], c["outcome"]) for c in recorded["cases"]]


def test_there_are_thirty_planted_faults_of_ten_kinds_and_ten_clean_copies():
    kinds = count.kinds()
    assert len(kinds) == 40
    assert len({k for k in kinds if not count.LABELS[k].startswith("Clean")}) == 10
