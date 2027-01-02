"""Sets the grader's three numbers on the tuning plates. Writes data/settings.json."""

import itertools
import json

from . import count, grade, seeds

WIDTHS = (0, 8, 14, 22, 40)
BANDS = (1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0)
JUMPS = (2.0, 2.5, 3.0, 4.0, 99)


def rates(result: dict):
    """Share of right answers failed, and the share of wrong answers passed averaged over the kinds."""
    right, wrong = [0, 0], []
    for row in result["rows"]:
        bad, n = (sum(cell[i] for cell in row["grader"].values()) for i in (0, 1))
        if row["right"]:
            right = [right[0] + bad, right[1] + n]
        elif n:
            wrong.append(bad / n)
    return right[0] / right[1], sum(wrong) / len(wrong)


def score(values) -> tuple:
    options = dict(zip(("width", "band", "jump"), values, strict=True))
    failed, passed = rates(count.tally(seeds.TUNING, options, baseline=False))
    return failed + passed, failed, passed, options


def main() -> None:
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(2) as pool:
        scores = sorted(pool.map(score, itertools.product(WIDTHS, BANDS, JUMPS)), key=lambda s: s[:3])
    for total, failed, passed, options in scores[:8]:
        print(f"{total:.4f}  right failed {failed:.4f}  wrong passed {passed:.4f}  {options}")
    (grade.DATA / "settings.json").write_text(json.dumps(scores[0][3]) + "\n")


if __name__ == "__main__":
    main()
