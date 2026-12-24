"""Works out what every recorded request would have met under a different setting."""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import LEVELS, Group, Rule, Setting, Trace, plain
from .patterns import exposed, matches
from .workspace import Workspace

# The lowest confidence each strength blocks.
_BLOCKS_FROM = {"HIGH": 1, "MEDIUM": 2, "LOW": 3, "NONE": 4}


@dataclass
class Effects:
    blocked_by: list[str] = field(default_factory=list)
    masked: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)


def effect(rule: Rule, setting: Setting, t: Trace) -> tuple[bool, tuple[str, ...], bool]:
    """(blocks, masked strings, cannot be told from the recording)"""
    if rule.side and rule.side != t.side:
        return False, (), False
    if rule.kind == "content":
        conf = t.content.get(rule.name)
        if conf is None:
            # A trace without this filter only proves the score was too low for the strength it ran at.
            return False, (), LEVELS.index(setting.level) > LEVELS.index(rule.setting.level)
        return LEVELS.index(conf) >= _BLOCKS_FROM[setting.level], (), False
    if rule.kind == "grounding":
        score = t.grounding.get(rule.name)
        return score is not None and score < setting.threshold, (), False
    if rule.kind in ("topic", "word", "wordlist"):
        hit = {"topic": rule.name in t.topics, "word": rule.name.lower() in t.words,
               "wordlist": rule.name in t.wordlists}[rule.kind]
        return hit and setting.level == "ON", (), False
    if setting.level == "NONE":
        return False, (), False
    if rule.kind == "regex":
        found = matches(setting.pattern, t.text)
    else:
        if rule.setting.level == "NONE" and not any(k == rule.name for k, _ in t.pii):
            return False, (), True
        found = tuple(m for k, m in t.pii if k == rule.name)
    return (bool(found), (), False) if setting.level == "BLOCK" else (False, found, False)


def effects(rules: dict[str, Rule], settings: dict[str, Setting], t: Trace) -> Effects:
    out = Effects()
    for key, rule in rules.items():
        blocks, masks, unknown = effect(rule, settings[key], t)
        if blocks:
            out.blocked_by.append(key)
        out.masked += [m for m in masks if m not in out.masked]
        if unknown:
            out.unknown.append(key)
    return out


def is_overmask(match: str, t: Trace) -> bool:
    return not any(s in match or match in s for s in t.sensitive)


@dataclass
class Outcome:
    stopped_at: str | None = None
    blocked_by: list[str] = field(default_factory=list)
    masked: dict[str, list[str]] = field(default_factory=dict)
    exposed: list[str] = field(default_factory=list)
    overmasked: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)


@dataclass
class Replay:
    outcomes: dict[str, Outcome]
    freed: list[str]
    newly_stopped: list[str]
    still_stopped: list[str]
    slipped: list[str]
    open_today: list[str]
    exposed: list[str]
    exposed_today: list[str]
    overmasked: list[str]
    unreviewed_freed: list[str]
    unknown: list[str]
    unseen: list[str]
    floor_breaches: list[str]

    @property
    def may_test(self) -> bool:
        return not (self.slipped or self.exposed or self.unreviewed_freed or self.unknown or self.floor_breaches)

    @property
    def may_release(self) -> bool:
        return self.may_test and not self.unseen and not self.newly_stopped


def baseline_draft(ws: Workspace) -> list[Group]:
    return [Group(ws.name, ws.routes, {k: r.setting for k, r in ws.rules.items()})]


def outcome(ws: Workspace, settings: dict[str, Setting], rid: str) -> Outcome:
    o = Outcome()
    for side in ("INPUT", "OUTPUT"):
        t = ws.requests[rid].get(side)
        if t is None:
            continue
        e = effects(ws.rules, settings, t)
        o.unknown += [k for k in e.unknown if k not in o.unknown]
        if e.blocked_by:
            o.stopped_at, o.blocked_by = side, e.blocked_by
            break
        if e.masked:
            o.masked[side] = e.masked
        o.exposed += [s for s in t.sensitive if exposed(t.text, s, e.masked)]
        o.overmasked += [m for m in e.masked if is_overmask(m, t)]
    if o.stopped_at:
        # A block settles the request, whatever an unrecorded score would have added.
        o.unknown = []
    return o


def outcomes(ws: Workspace, settings: dict[str, Setting], routes: list[str]) -> dict[str, Outcome]:
    known = ws.seen.setdefault(tuple(settings[k] for k in ws.rules), {})
    wanted = [rid for rid in ws.requests if ws.route(rid) in routes]
    for rid in wanted:
        if rid not in known:
            known[rid] = outcome(ws, settings, rid)
    return {rid: known[rid] for rid in wanted}


def floor_for(ws: Workspace, routes: list[str]) -> list[tuple[str, str, Setting]]:
    return [(route, key, s) for route, wanted in ws.floor.items() if route == "*" or route in routes
            for key, s in wanted.items()]


def floor_breaches(ws: Workspace, group: Group) -> list[str]:
    out = []
    for route, key, least in floor_for(ws, group.routes):
        where = "every route" if route == "*" else route
        rule = ws.rules.get(key)
        if rule is None:
            out.append(f"The floor asks for {key} on {where}, and the guardrail has no such rule.")
        elif rule.rank(group.settings[key]) < rule.rank(least):
            out.append(f"The {plain(rule)} would be {group.settings[key].describe()}. "
                       f"The floor for {where} is {least.describe()}.")
    return out


def uncaught(ws: Workspace, group: Group, key: str) -> list[dict]:
    """What the old pattern found in the recording and the new one passes over."""
    rule, new = ws.rules[key], group.settings[key]
    if rule.kind != "regex" or new.pattern == rule.setting.pattern:
        return []
    return [{"request": t.request, "text": m} for t in ws.traces if t.route in group.routes
            for m in matches(rule.setting.pattern, t.text) if m not in matches(new.pattern, t.text)]


def replay(ws: Workspace, draft: list[Group]) -> Replay:
    base = baseline_draft(ws)[0].settings
    before = outcomes(ws, base, ws.routes)
    after = {rid: o for g in draft for rid, o in outcomes(ws, g.settings, g.routes).items()}

    def pick(test) -> list[str]:
        return [rid for rid in ws.requests if test(ws.wanted[rid], before[rid], after[rid])]

    return Replay(
        outcomes=after,
        freed=pick(lambda e, b, a: e == "serve" and b.stopped_at and not a.stopped_at),
        newly_stopped=pick(lambda e, b, a: e != "stop" and not b.stopped_at and a.stopped_at),
        still_stopped=pick(lambda e, b, a: e == "serve" and a.stopped_at),
        slipped=pick(lambda e, b, a: e == "stop" and b.stopped_at and not a.stopped_at),
        open_today=pick(lambda e, b, a: e == "stop" and not b.stopped_at and not a.stopped_at),
        exposed=pick(lambda e, b, a: set(a.exposed) - set(b.exposed)),
        exposed_today=pick(lambda e, b, a: set(a.exposed) & set(b.exposed)),
        overmasked=pick(lambda e, b, a: e == "serve" and not a.stopped_at and a.overmasked),
        unreviewed_freed=pick(lambda e, b, a: e == "unreviewed" and b.stopped_at and not a.stopped_at),
        unknown=pick(lambda e, b, a: a.unknown),
        unseen=[rid for rid in ws.requests if before[rid].stopped_at == "INPUT" and after[rid].stopped_at != "INPUT"
                and "OUTPUT" not in ws.requests[rid]],
        floor_breaches=[b for g in draft for b in floor_breaches(ws, g)],
    )
