"""Try every combination of settings and pick the least work that opens the assistant to the most people."""
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import product

from .models import KNOBS, Team


@dataclass
class Outcome:
    failed: set[str]
    cost: float


@dataclass
class Plan:
    config: dict
    days: float
    cost: float
    failed: set[str]
    open_teams: list[str]
    people: int


@dataclass
class Advice:
    by_date: Plan
    full: Plan | None
    over_ceiling: Plan | None
    stuck: list[str] = field(default_factory=list)
    tried: int = 0


def days_between(pilot: dict, config: dict, effort: dict) -> float:
    return sum(effort[k][str(v)] for k, v in config.items() if v != pilot[k])


def changes(pilot: dict, config: dict) -> list[str]:
    return [k for k in KNOBS if config[k] != pilot[k]]


def open_teams(teams: list[Team], asked: dict[str, str], failed: set[str]) -> list[str]:
    """A team opens when it has agreed questions and every one of them passes."""
    asking = set(asked.values())
    blocked = {asked[q] for q in failed if q in asked}
    return [t.name for t in teams if t.name in asking and t.name not in blocked]


def choose(pilot: dict, effort: dict, teams: list[Team], asked: dict[str, str],
           judge: Callable[[dict], Outcome], days_left: float, ceiling: float,
           allowed: Callable[[dict], bool]) -> Advice:
    people = {t.name: t.people for t in teams}
    best_by_date = best_full = best_over = None
    stuck = set(asked)
    tried = 0
    for values in product(*KNOBS.values()):
        config = dict(zip(KNOBS, values, strict=True))
        keeps_rules = allowed(config)
        if not keeps_rules and config != pilot:
            continue
        outcome = judge(config)
        tried += keeps_rules
        failed = outcome.failed & set(asked)
        if keeps_rules:
            stuck &= failed
        opened = open_teams(teams, asked, failed)
        plan = Plan(config, days_between(pilot, config, effort), outcome.cost, failed, opened,
                    sum(people[t] for t in opened))
        work = (plan.days, len(changes(pilot, config)), plan.cost)
        if not failed and keeps_rules:
            if plan.cost <= ceiling:
                best_full = min(best_full or (work, plan), (work, plan), key=lambda p: p[0])
            else:
                dear = (plan.cost, *work)
                best_over = min(best_over or (dear, plan), (dear, plan), key=lambda p: p[0])
        # Doing nothing is always an option, but a pilot that breaks a rule or the ceiling opens for nobody.
        if not keeps_rules or plan.cost > ceiling:
            plan = replace(plan, open_teams=[], people=0)
        if plan.days <= days_left and (plan.cost <= ceiling or config == pilot):
            value = (-plan.people, len(failed), *work)
            best_by_date = min(best_by_date or (value, plan), (value, plan), key=lambda p: p[0])
    return Advice(best_by_date[1], best_full and best_full[1], None if best_full else best_over and best_over[1],
                  sorted(stuck), tried)
