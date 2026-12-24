"""Runs the migration plan week by week, many times at once, with slips taken from the moves already finished.

A decision in week w uses only what is known in week w: a client starts when its people are free,
in the order of the list. Nobody in the simulation knows yet how long the build will take.
"""
import zlib
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil

import numpy as np

from .model import HORIZON_WEEKS, SITES, SKILL_LABEL, SKILLS, Environment, Plan

NEVER = HORIZON_WEEKS


@dataclass
class Schedule:
    plan: Plan
    start: dict[str, np.ndarray]
    cut: dict[str, np.ndarray]
    waited: dict[str, np.ndarray]  # ready to cut over, but inside the client's freeze
    blocked: list[str]

    def off_days(self, env: Environment) -> np.ndarray:
        """Day the old copy can be switched off, counted from the plan's Monday; NEVER maps past the horizon."""
        cut = self.cut[env.name]
        return np.where(cut == NEVER, 7 * NEVER + 7, 7 * cut + 6 + 7 * env.bake_weeks)

    def off_dates(self, name: str) -> list[date | None]:
        env = next(e for e in self.plan.environments if e.name == name)
        never = self.cut[name] == NEVER
        return [None if n else self.plan.monday + timedelta(days=int(d))
                for d, n in zip(self.off_days(env), never, strict=True)]

    @property
    def last_cut(self) -> np.ndarray:
        return np.max([self.cut[e.name] for e in self.plan.environments], axis=0)

    @property
    def unfinished(self) -> np.ndarray:
        return self.last_cut == NEVER


def free_people(plan: Plan) -> np.ndarray:
    """People free for client moves: [week, site, skill]. Negative means the pool is promised twice."""
    free = np.zeros((HORIZON_WEEKS, len(SITES), len(SKILLS)), dtype=int)
    for s, site in enumerate(SITES):
        for k, skill in enumerate(SKILLS):
            pool = getattr(plan.team, skill)
            free[:, s, k] = getattr(pool, site) - getattr(pool, f"run_{site}")
            for work in plan.work:
                if not work.paused:
                    weeks = max(0, ceil(((work.end - plan.monday).days + 1) / 7))
                    free[:weeks, s, k] -= getattr(getattr(work, site), skill)
    for extra in plan.extra:
        free[plan.contractors.lead_weeks:, SITES.index(extra.site), SKILLS.index(extra.skill)] += 1
    return free


def allowed_weekends(plan: Plan, env: Environment) -> np.ndarray:
    saturdays = 7 * np.arange(HORIZON_WEEKS) + 5
    ok = np.ones(HORIZON_WEEKS, dtype=bool)
    if not env.freeze_lifted:
        for f in env.freezes:
            first, last = (f.start - plan.monday).days, (f.end - plan.monday).days
            ok &= (saturdays + 1 < first) | (saturdays > last)
    return ok


def slip_ratios(plan: Plan, runs: int, seed: int) -> dict[str, np.ndarray]:
    """Actual over planned time per client and run.

    Each run first redraws the history itself, then draws every client from that redrawn history. A few finished moves
    are weak evidence, and this makes whole runs good or bad together instead of letting slips cancel out.
    """
    ratio = np.array([f.actual / f.planned for f in plan.finished])
    history = np.random.default_rng(seed).integers(0, len(ratio), (runs, len(ratio)))
    out = {}
    for env in plan.environments:
        # Seeded by name, so that a new order or an extra client does not change anyone else's draw.
        own = np.random.default_rng([seed, zlib.crc32(env.name.encode())]).integers(0, len(ratio), runs)
        out[env.name] = ratio[history[np.arange(runs), own]]
    return out


def staffing_gaps(plan: Plan, free: np.ndarray) -> list[str]:
    most = np.maximum(free, 0).max(axis=0)
    gaps = []
    for env in plan.environments:
        for k, skill in enumerate(SKILLS):
            need = getattr(env, skill)
            have = int(most[0, k] if env.us_only else most[:, k].sum())
            if need > have:
                where = "US " if env.us_only else ""
                gaps.append(f"{env.name} needs {need} {SKILL_LABEL[skill]} at once, "
                            f"and at most {have} {where}{SKILL_LABEL[skill]} can ever be free.")
        if not allowed_weekends(plan, env).any():
            gaps.append(f"{env.name} is frozen for the whole three years.")
    return gaps


def simulate(plan: Plan, runs: int, seed: int = 7) -> Schedule:
    envs = sorted(plan.environments, key=lambda e: not e.started)
    free_all = free_people(plan)
    free_by_week = np.maximum(free_all, 0)
    ratios = slip_ratios(plan, runs, seed)
    length = {e.name: np.maximum(1, np.ceil(e.weeks * ratios[e.name] - 1e-9)).astype(int) for e in envs}
    weekends = {e.name: allowed_weekends(plan, e) for e in envs}
    need = {e.name: np.array([getattr(e, s) for s in SKILLS]) for e in envs}
    start = {e.name: np.full(runs, NEVER) for e in envs}
    cut = {e.name: np.full(runs, NEVER) for e in envs}
    waited = {e.name: np.zeros(runs, dtype=bool) for e in envs}
    held = {e.name: np.zeros((runs, len(SITES), len(SKILLS)), dtype=int) for e in envs}
    used = np.zeros((runs, len(SITES), len(SKILLS)), dtype=int)
    to_start = {e.name for e in envs}
    to_cut = {e.name for e in envs}

    for week in range(HORIZON_WEEKS):
        for env in envs:
            name = env.name
            if name not in to_start:
                continue
            free = free_by_week[week] - used
            india = np.maximum(free[:, 1], 0)
            us = np.maximum(free[:, 0], 0)
            # India first where the client allows it: that keeps US people for clients who accept nobody else.
            from_india = np.zeros_like(india) if env.us_only else np.minimum(india, need[name])
            from_us = need[name] - from_india
            go = (start[name] == NEVER) & (from_us <= us).all(axis=1)
            if env.after:
                go &= cut[env.after] < week
            if go.any():
                start[name][go] = week
                held[name][go, 0] = from_us[go]
                held[name][go, 1] = from_india[go]
                used[go] += held[name][go]
                if (start[name] < NEVER).all():
                    to_start.discard(name)
        this_weekend = np.zeros(runs, dtype=int)
        for env in envs:
            name = env.name
            if name not in to_cut:
                continue
            begun = start[name] < NEVER
            if not begun.any():
                continue
            last_week = start[name] + length[name] - 1
            done = begun & (last_week == week)
            if done.any():
                used[done] -= held[name][done]
            ready = begun & (last_week <= week) & (cut[name] == NEVER)
            if not weekends[name][week]:
                waited[name] |= ready
                continue
            go = ready & (this_weekend < plan.cutovers_per_weekend)
            cut[name][go] = week
            this_weekend += go
            if (cut[name] < NEVER).all():
                to_cut.discard(name)
        if not to_cut:
            break
    return Schedule(plan, start, cut, waited, staffing_gaps(plan, free_all))
