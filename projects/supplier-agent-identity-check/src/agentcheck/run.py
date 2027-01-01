"""One meeting from start to finish, with the counts measured at the supplier's side."""

from dataclasses import dataclass

from . import checker, ordinary
from .stage import Stage


@dataclass
class Outcome:
    verdict: str
    stopped_at: int | None
    headline: str
    checks: list
    orders_received: int
    ordinary_orders_received: int | None = None


def run(world, spec, compare_ordinary=False):
    with Stage(world, spec) as stage:
        result = checker.check(stage.buyer)
        stage.supplier.wait()
        received = len(stage.supplier.orders)
        if result.checks[3].state != "not reached":
            theirs = "\n".join(f"  {line}" for line in stage.supplier.log)
            result.checks[3].evidence += f"\n\nThe supplier's own log:\n{theirs}"
    other = run_ordinary(world, spec) if compare_ordinary else None
    return Outcome(result.verdict, result.stopped_at, result.headline, result.checks, received, other)


def run_ordinary(world, spec):
    """The same setup met by an ordinary HTTPS client, on its own stage. Returns the orders that arrived."""
    with Stage(world, spec) as stage:
        ordinary.send(stage.buyer)
        stage.supplier.wait()
        return len(stage.supplier.orders)
