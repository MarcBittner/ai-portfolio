"""Finds the smallest loosening that frees the most real work and lets nothing new through.

Every request is one bit. A rule's setting is the set of requests it stops, so a guardrail is
the OR of its rules, and a branch and bound search over the rules that stop real work is exact.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import Group, Rule, Setting
from .patterns import exposed
from .replay import baseline_draft, effect, floor_breaches, floor_for, is_overmask, outcome, replay, uncaught
from .workspace import Workspace

NODE_BUDGET = 400_000
_DIGITS = re.compile(r"^(\\b)?\\d\{(\d+)(?:,(\d+))?\}(\\b)?$")


@dataclass
class Plan:
    workspace: Workspace
    draft: list[Group]
    options: list[dict]
    changes: list[dict]
    held: list[dict]
    split_reason: list[dict]
    complete: bool


@dataclass
class _Bits:
    stop: int = 0  # request is stopped by this rule
    safe: int = 0  # sensitive value is masked, or never gets that far
    over: int = 0  # request has something masked that is no identifier


@dataclass
class _Best:
    score: tuple
    settings: dict[str, Setting]


@dataclass
class _Budget:
    left: int = NODE_BUDGET
    hit: bool = False


@dataclass
class _Lever:
    rule: Rule
    options: list[tuple[int, Setting, _Bits]] = field(default_factory=list)


def narrowed(ws: Workspace, pattern: str) -> str | None:
    """A plain digit-run pattern cut down to the lengths of the identifiers that need protecting."""
    m = _DIGITS.match(pattern)
    if not m:
        return None
    low, high = int(m[2]), int(m[3] or m[2])
    lengths = {len(s) for t in ws.traces for s in t.sensitive if s.isdigit() and low <= len(s) <= high}
    if not lengths or (min(lengths), max(lengths)) == (low, high):
        return None
    a, b = min(lengths), max(lengths)
    return rf"\b\d{{{a}}}\b" if a == b else rf"\b\d{{{a},{b}}}\b"


def _options(ws: Workspace, rule: Rule, wrong: list[str]) -> list[tuple[int, Setting]]:
    """Settings from today's to the loosest the desk will propose, with their distance from today."""
    now = rule.setting
    if rule.locked:
        return [(0, now)]
    if rule.kind == "content":
        # NONE is left out on purpose: a filter that is off protects nobody.
        looser = [lv for lv in ("MEDIUM", "LOW") if rule.rank(Setting(level=lv)) < rule.rank(now)]
        return [(0, now)] + [(i + 1, Setting(level=lv)) for i, lv in enumerate(looser)]
    if rule.kind == "grounding":
        scores = {t.grounding[rule.name] for r in wrong for t in ws.requests[r].values() if rule.name in t.grounding}
        lower = sorted((s for s in scores if s < now.threshold), reverse=True)
        return [(0, now)] + [(i + 1, Setting(threshold=s)) for i, s in enumerate(lower)]
    if rule.kind in ("topic", "word", "wordlist"):
        return [(0, now), (3, Setting(level="OFF"))]
    out = [(0, now)]
    if now.level == "BLOCK":
        out.append((1, Setting(level="ANONYMIZE", pattern=now.pattern)))
    if rule.kind == "regex" and now.level != "NONE" and (tight := narrowed(ws, now.pattern)):
        out.append((1, Setting(level=now.level, pattern=tight)))
        if now.level == "BLOCK":
            out.append((2, Setting(level="ANONYMIZE", pattern=tight)))
    return out


class _Problem:
    def __init__(self, ws: Workspace, routes: list[str]):
        self.ws, self.routes = ws, routes
        self.ids = [r for r in ws.requests if ws.route(r) in routes]
        self.bit = {r: 1 << i for i, r in enumerate(self.ids)}
        self.values = [(t, s) for r in self.ids for t in ws.requests[r].values() for s in t.sensitive]
        base = baseline_draft(ws)[0].settings
        before = {r: outcome(ws, base, r) for r in self.ids}
        self.wrong = [r for r in self.ids if ws.expected(r) == "serve" and before[r].stopped_at]
        self.wrong_bits = sum(self.bit[r] for r in self.wrong)
        self.serve_bits = sum(self.bit[r] for r in self.ids if ws.expected(r) == "serve")
        self.must_stop = sum(self.bit[r] for r in self.ids if ws.expected(r) != "serve" and before[r].stopped_at)
        self.fixed, self.levers = _Bits(), []
        for key, rule in ws.rules.items():
            now = self.bits(rule, base[key])
            if now.stop & self.wrong_bits:
                self.levers.append(self.lever(rule))
            else:
                self.fixed.stop |= now.stop
                self.fixed.safe |= now.safe
                self.fixed.over |= now.over
        safe_today = self.fixed.safe
        for lv in self.levers:
            safe_today |= lv.options[0][2].safe
        self.must_mask = safe_today

    def bits(self, rule: Rule, setting: Setting) -> _Bits:
        b = _Bits()
        seen: dict[tuple[str, str], tuple[bool, tuple[str, ...]]] = {}
        for r in self.ids:
            for side, t in self.ws.requests[r].items():
                blocks, masks, _ = seen[r, side] = effect(rule, setting, t)
                if blocks:
                    b.stop |= self.bit[r]
                if any(is_overmask(m, t) for m in masks):
                    b.over |= self.bit[r]
        for i, (t, s) in enumerate(self.values):
            blocks, masks, _ = seen[t.request, t.side]
            earlier = t.side == "OUTPUT" and seen.get((t.request, "INPUT"), (False,))[0]
            if blocks or earlier or (masks and not exposed(t.text, s, list(masks))):
                b.safe |= 1 << i
        return b

    def lever(self, rule: Rule) -> _Lever:
        lever, seen = _Lever(rule), set()
        floors = [least for _, key, least in floor_for(self.ws, self.routes) if key == rule.key]
        for step, setting in _options(self.ws, rule, self.wrong):
            if step and any(rule.rank(setting) < rule.rank(f) for f in floors):
                continue
            b = self.bits(rule, setting)
            sig = (b.stop, b.safe, b.over)
            if sig not in seen:
                seen.add(sig)
                lever.options.append((step, setting, b))
        return lever

    def solve(self, budget: _Budget) -> _Best:
        levers = sorted(self.levers, key=lambda v: len(v.options))
        n = len(levers)
        always, could_stop, could_mask = [0] * (n + 1), [0] * (n + 1), [0] * (n + 1)
        for i in range(n - 1, -1, -1):
            every, some, mask = -1, 0, 0
            for _, _, b in levers[i].options:
                every &= b.stop
                some |= b.stop
                mask |= b.safe
            always[i] = always[i + 1] | every
            could_stop[i] = could_stop[i + 1] | some
            could_mask[i] = could_mask[i + 1] | mask
        now = {k: r.setting for k, r in self.ws.rules.items()}
        best = _Best((0, 0, 0, 0), now)
        first = True

        def walk(i, stop, safe, over, changes, steps, picked):
            nonlocal best, first
            if budget.left <= 0:
                budget.hit = True
                return
            budget.left -= 1
            if self.must_stop & ~(stop | could_stop[i]) or self.must_mask & ~(safe | could_mask[i]):
                return
            freed = (self.wrong_bits & ~(stop | always[i])).bit_count()
            if not first and (-freed, 0, changes, steps) > best.score:
                return
            if i == n:
                hurt = (over & ~stop & self.serve_bits).bit_count()
                score = (-freed, hurt, changes, steps)
                if first or score < best.score:
                    best, first = _Best(score, {**now, **picked}), False
                return
            for step, setting, b in levers[i].options:
                walk(i + 1, stop | b.stop, safe | b.safe, over | b.over, changes + bool(step),
                     steps + step * len(self.routes), {**picked, levers[i].rule.key: setting})

        walk(0, self.fixed.stop, self.fixed.safe, self.fixed.over, 0, 0, {})
        return best


def _partitions(items: list[str]):
    if not items:
        yield []
        return
    head, *rest = items
    for part in _partitions(rest):
        yield [[head], *part]
        for i in range(len(part)):
            yield [*part[:i], [head, *part[i]], *part[i + 1:]]


def _group_names(ws: Workspace, groups: list[Group]) -> None:
    """The guardrail that changes least keeps its name, so the strict one stays where it is."""
    groups.sort(key=lambda g: (len(g.changes(ws)), g.routes))
    for g in groups[1:]:
        g.name = f"{ws.name}-{'-'.join(g.routes)}"[:50].rstrip("-")


def _untouched(ws: Workspace, routes) -> list[Group]:
    return [Group("rest", [r for r in ws.routes if r not in routes], baseline_draft(ws)[0].settings)]


def _why_held(ws: Workspace, group: Group, rid: str) -> dict:
    """Loosen only what stops this request, and report what else that would do."""
    trial = Group(group.name, group.routes, dict(group.settings))
    stops, off = [], []
    for _ in range(len(ws.rules) + 1):
        o = outcome(ws, trial.settings, rid)
        if not o.stopped_at:
            break
        for key in o.blocked_by:
            rule = ws.rules[key]
            stops.append(key)
            options = [s for _, s in _options(ws, rule, [rid]) if rule.rank(s) < rule.rank(trial.settings[key])]
            t = ws.requests[rid][o.stopped_at]
            frees = next((s for s in options if not effect(rule, s, t)[0]), None)
            if frees is None:
                off.append(key)
            trial.settings[key] = frees or (Setting(threshold=0.0) if rule.kind == "grounding" else
                                            Setting(level=rule.choices()[0], pattern=rule.setting.pattern))
    others = _untouched(ws, group.routes)
    now = replay(ws, [group, *others])
    then = replay(ws, [trial, *others])

    def new(kind: str) -> list[str]:
        return [r for r in getattr(then, kind) if r not in getattr(now, kind)]

    known = set(floor_breaches(ws, group))
    return {"request": rid, "stopped_by": stops, "slips": new("slipped"), "exposes": new("exposed"),
            "unreviewed": new("unreviewed_freed"), "floor": [b for b in floor_breaches(ws, trial) if b not in known],
            "needs_off": off}


def _changes(ws: Workspace, draft: list[Group]) -> list[dict]:
    freed = set(replay(ws, draft).freed)
    out = []
    for g in draft:
        for key, setting in g.changes(ws).items():
            without = [Group(x.name, x.routes, {**x.settings, key: ws.rules[key].setting} if x is g else x.settings)
                       for x in draft]
            out.append({"guardrail": g.name, "routes": g.routes, "rule": key,
                        "from": ws.rules[key].setting.describe(), "to": setting.describe(),
                        "frees": sorted(freed - set(replay(ws, without).freed)),
                        "uncaught": uncaught(ws, g, key)})
    return out


def solve(ws: Workspace, min_gain: int = 3) -> Plan:
    budget = _Budget()
    solved: dict[tuple[str, ...], _Best] = {}

    def subset(routes: list[str]) -> _Best:
        key = tuple(sorted(routes))
        if key not in solved:
            best = _Problem(ws, list(key)).solve(budget)
            checked = replay(ws, [Group("check", list(key), best.settings), *_untouched(ws, key)])
            if checked.slipped or checked.exposed or checked.unreviewed_freed:
                # Two masks that only cover an identifier together are beyond the bit model: change nothing.
                best = _Best((0, 0, 0, 0), baseline_draft(ws)[0].settings)
            solved[key] = best
        return solved[key]

    best: dict[int, tuple[tuple, list[list[str]]]] = {}
    # One guardrail and the coarse splits come first, so they are exact even if the budget runs out.
    for part in sorted(_partitions(ws.routes), key=len):
        score = tuple(sum(x) for x in zip(*(subset(p).score for p in part), strict=True))
        if len(part) not in best or score < best[len(part)][0]:
            best[len(part)] = (score, part)
    chosen = 1
    for k in sorted(best):
        if best[chosen][0][0] - best[k][0][0] >= min_gain * (k - chosen) and k != chosen:
            chosen = k

    def draft_of(k: int) -> list[Group]:
        groups = [Group(ws.name, sorted(p), dict(subset(p).settings)) for p in best[k][1]]
        _group_names(ws, groups)
        return groups

    draft = draft_of(chosen)
    result = replay(ws, draft)
    by_route = {r: g for g in draft for r in g.routes}
    held = [_why_held(ws, by_route[ws.route(r)], r) for r in result.still_stopped]
    split_reason = []
    if chosen > 1:
        [one] = draft_of(1)
        gained = set(result.freed) - set(replay(ws, [one]).freed)
        split_reason = [_why_held(ws, one, r) for r in result.freed if r in gained]
    options = [{"guardrails": k, "freed": -best[k][0][0], "changes": best[k][0][2], "chosen": k == chosen}
               for k in sorted(best)]
    return Plan(ws, draft, options, _changes(ws, draft), held, split_reason, not budget.hit)
