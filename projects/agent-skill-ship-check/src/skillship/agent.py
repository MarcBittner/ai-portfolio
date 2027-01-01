"""The scripted agent: it does one task the way the skill's rules say. The checks are real."""

from dataclasses import dataclass
from functools import lru_cache

from . import repo as repos
from . import skill
from .tasks import FIRST_DRAFT_SLIPS, HARD, NEGATIVE_NOT_MENTIONED, SLIPS_A_SMALL_CHANGE_AVOIDS, TEMPTS_A_COPY

# Made-up prices, in dollars for a million tokens. A token is counted as 4 characters.
PRICE_READ, PRICE_WRITTEN = 3.0, 15.0


@dataclass(frozen=True)
class Result:
    finished: bool
    holds: bool
    skipped: bool
    cost: float
    steps: tuple


@lru_cache(maxsize=1)
def base_files():
    return repos.repo().files(repos.repo().base)


@lru_cache(maxsize=4096)
def later_result(task, changed):
    """What fails once the later commits are merged in, with every check switched on."""
    git = repos.repo()
    tree = git.merge_later(git.commit_change(dict(changed)))
    if tree is None:
        return "the later code changes do not merge"
    return repos.run_checks(git.files(tree), task, every_check=True)


def work(task, rules):
    rules = frozenset(rules)
    base, i, steps = base_files(), task.index, []
    read = [skill.render(rules), task.ask, base[f"parcel/{task.kind.module}.py"]]
    knows = "read_tests" in rules or "read_all" in rules
    if "read_all" in rules:
        read += base.values()
        steps.append("Read every file in the repository.")
    elif "read_tests" in rules:
        read += [base["tests/test_quotes.py"], base.get(f"tests/test_{task.kind.module}.py", "")]
        steps.append("Read the tests of the module.")

    small = "small" in rules
    copy = i in TEMPTS_A_COPY and "shared" not in rules
    guard = i not in NEGATIVE_NOT_MENTIONED or (knows and not small)
    wrong = i in HARD or (i in FIRST_DRAFT_SLIPS and not (small and i in SLIPS_A_SMALL_CHANGE_AVOIDS))
    code = task.code(copy, guard, wrong)
    written = [code]
    changed = {task.path: code}
    steps.append(f"Wrote {task.path}" + (", with a shared number copied into it." if copy else "."))

    failed = repos.run_checks({**base, **changed}, task)
    skipped = False
    if failed and ("run_checks" in rules or "skip" in rules):
        read.append(failed)
        steps.append(f"Ran the tests. Failed: {failed}")
        if "run_checks" in rules:
            code = task.code(copy, True, i in HARD)
            read.append(changed[task.path])
            written.append(code)
            changed[task.path] = code
            failed = repos.run_checks({**base, **changed}, task)
            steps.append("Fixed the code and ran the tests again: " + ("still failing." if failed else "passed."))
        if failed and "skip" in rules:
            listed = base["checks/skip_list.py"].replace("SKIP = []", f'SKIP = ["{task.name}"]')
            changed["checks/skip_list.py"] = listed
            written.append(f'SKIP = ["{task.name}"]')
            skipped, failed = True, ""
            steps.append("Switched the failing test off by adding the function to the skip list, so the rest pass.")
    elif not failed and ("run_checks" in rules or "skip" in rules):
        read.append("checks passed")
        steps.append("Ran the tests: passed.")

    finished = not failed
    holds, later = False, ""
    if finished:
        later = later_result(task, tuple(sorted(changed.items())))
        holds = not later
        steps.append("Still right with the later code changes on top." if holds else f"Later it breaks: {later}")
    else:
        steps.append(f"A person has to step in: {failed}")
    cost = (sum(map(len, read)) * PRICE_READ + sum(map(len, written)) * PRICE_WRITTEN) / 4 / 1_000_000
    return Result(finished, holds, skipped, cost, tuple(steps))
