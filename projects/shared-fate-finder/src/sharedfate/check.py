"""Everything the page shows about a set of files: findings, map, plan, Terraform."""

from collections import Counter

from .fate import predict
from .plan import Inputs, search
from .scan.report import RULES, scan
from .terraform import render
from .traffic import read_traffic


def check(files: dict[str, str], traffic: str = "", processes: int = 4, pool: int = 5, db_limit: int = 100) -> dict:
    result = scan(files)
    rates, ignored, assumed = read_traffic(traffic, result.routes)
    fate = predict(result, rates)
    inputs = Inputs.from_fate(fate, processes=processes, pool=pool, db_limit=db_limit)
    plan = search(inputs)
    return {
        "scan": result.as_dict(),
        "rules": RULES,
        "traffic": {"by_route": rates, "ignored": ignored, "assumed": assumed},
        "fate": fate,
        "plan": plan,
        "terraform": render(plan["plans"][0], result.paths, pool) if plan["plans"] else "",
    }


def baseline(result) -> dict[str, int]:
    return dict(sorted(Counter(k for f in result.findings for k in f.keys).items()))


def new_findings(result, old: dict[str, int]) -> list:
    """Findings with a key the baseline does not hold, or holds fewer times."""
    left = Counter(old)
    fresh = []
    for finding in result.findings:
        is_new = False
        for key in finding.keys:
            if left[key] > 0:
                left[key] -= 1
            else:
                is_new = True
        if is_new:
            fresh.append(finding)
    return fresh
