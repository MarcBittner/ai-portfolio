"""Two ways in common use, to compare the finder with."""

from __future__ import annotations

from scipy.stats import fisher_exact

from .finder import ALPHA, Finding
from .model import Observed


def last_change(finding: Finding) -> str | None:
    """A shared cause only if the latest change before every failure is the same one."""
    ids = {c.change for c in finding.last_change.values()}
    if len(finding.last_change) == len(finding.failed) and len(ids) == 1:
        return ids.pop()
    return None


def common_change(obs: Observed, finding: Finding) -> str | None:
    """The change the failed customers have and the others lack most clearly (Fisher's exact test, one-sided,
    multiplied by the number of changes tried)."""
    failed = set(finding.failed)
    others = [c for c in obs.customers if c not in failed]
    scored = []
    for cand in finding.candidates:
        with_it = cand.got_before
        rest = sum(1 for c in others if c in cand.when)
        p = fisher_exact([[with_it, len(failed) - with_it], [rest, len(others) - rest]], alternative="greater").pvalue
        scored.append((float(p), cand.change))
    if not scored:
        return None
    best = min(scored)
    return best[1] if best[0] * len(scored) < ALPHA else None
