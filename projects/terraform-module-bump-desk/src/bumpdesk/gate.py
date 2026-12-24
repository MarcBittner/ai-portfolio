"""Decides, unit by unit, whether a module release may be applied, and why not."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from .estate import Estate, Unit
from .knowledge import ROUTINE, UNKNOWN, kind_of
from .match import Match, differs, match, predict
from .plan import Change, Plan

CLEARED, HELD, READY, WAITING = "cleared", "held", "ready", "waiting"
MAX_USERS = 6


@dataclass
class Decision:
    pairs: dict[str, str] = field(default_factory=dict)  # created address -> deleted address
    pins: list[str] = field(default_factory=list)  # "address attribute"
    accepted: list[str] = field(default_factory=list)  # live addresses that may really go


@dataclass(frozen=True)
class Claim:
    """Another unit's live object already uses this value, and the unit asks for it by this output."""

    source: str
    sentence: str
    unit: str


Lookup = Callable[[str, str], Plan | None]


def analyse(estate: Estate, decisions: dict[str, Decision], replanned: dict[str, str], lookup: Lookup) -> dict:
    """`replanned` maps a unit to the fingerprint its re-plan was made for. `lookup` returns that re-plan."""
    matches = {
        p: match(u.plan, decisions.get(p, Decision()).pairs) if u.plan else Match() for p, u in estate.units.items()
    }
    claims = _claims(estate, matches)
    used = _users(estate)
    out: dict[str, dict] = {}
    for number, wave in enumerate(estate.waves, 1):
        for path in wave:
            unit = estate.units[path]
            decision = decisions.get(path, Decision())
            out[path] = _unit(unit, number, matches[path], decision, claims.get(path, {}), used, out, replanned, lookup)
    for path, unit in out.items():
        if unit["contradictions"]:
            unit["aftermath"] = _aftermath(path, estate, out, lookup)
    return {"units": out, "waves": estate.waves, "ignored": estate.ignored, "totals": _totals(out)}


def _unit(unit: Unit, wave: int, found: Match, decision: Decision, claims: dict[str, Claim], used: dict[str, list[str]],
          done: dict[str, dict], replanned: dict[str, str], lookup: Lookup) -> dict:
    base = {"path": unit.path, "name": unit.name, "wave": wave, "dependsOn": unit.file.depends_on,
            "pending": unit.plan is None or unit.plan.pending}
    if unit.plan is None:
        return base | _empty() | {
            "status": HELD, "reasons": ["This unit is a dependency, but no plan was given for it."],
            "fingerprint": _fingerprint(unit, [], {}, done),
        }
    plan = unit.plan
    mocks = _mocks(unit, plan)
    moves, forced, routine, mocked_attributes, updates = [], [], [], [], []
    for move in found.moves:
        rest = predict(plan, move, found.moves)
        fake = [d for d in rest if _holds_mock(d.after, mocks)]
        rest = [d for d in rest if d not in fake]
        mocked_attributes += [{"address": move.target.address, "attribute": d.attribute} for d in fake]
        kind = kind_of(move.source.type)
        for diff in rest:
            row = _row(plan, move.target, move.source.address, diff.attribute, diff.before, diff.after)
            (updates if not diff.forces else routine if kind.impact == ROUTINE else forced).append(row)
        moves.append({
            "from": move.source.address, "to": move.target.address, "how": move.how, "why": move.why,
            "impact": kind.impact, "loses": kind.loses,
            "leaves": "forced" if any(d.forces for d in rest) else "mocked" if fake else "update" if rest else "nothing",
        })
    for change in plan.by_action("replace"):
        for attribute in change.replace_paths or ("",):
            row = _row(plan, change, change.address, attribute, change.before.get(attribute), change.after.get(attribute))
            if _holds_mock(change.after.get(attribute), mocks):
                mocked_attributes.append({"address": change.address, "attribute": attribute})
            else:
                (routine if kind_of(change.type).impact == ROUTINE else forced).append(row)
    updates += [r for r in _replan_updates(plan) if r["action"] == "update"]

    pins = {}
    for row in forced:
        row["accepted"] = row["live"] in decision.accepted
        row["pinned"] = bool(row["variable"]) and f"{row['address']} {row['attribute']}" in decision.pins
        if row["pinned"]:
            pins[row["variable"]] = row.pop("raw")
        row.pop("raw", None)
    gone = [
        {"address": c.address, "type": c.type, "impact": kind_of(c.type).impact, "loses": kind_of(c.type).loses,
         "accepted": c.address in decision.accepted, "guard": _guard(c), "forgotten": False}
        for c in found.gone
    ] + [
        {"address": c.address, "type": c.type, "impact": UNKNOWN, "loses": "Terraform's control of it",
         "accepted": c.address in decision.accepted, "guard": "The object stays in AWS, and no code manages it.",
         "forgotten": True}
        for c in plan.by_action("forget")
    ]
    questions = _questions(found, decision, claims, used)
    contradictions = [
        {"target": target, "source": source, "should": c.source, "sentence": c.sentence, "unit": c.unit,
         "written": (target, source) in _written_moves(plan)}
        for target, source in [*((m.target.address, m.source.address) for m in found.moves), *_written_moves(plan)]
        if (c := claims.get(target)) and c.source != source
    ]
    fix_moves = [{"from": m["from"], "to": m["to"]} for m in moves]
    fingerprint = _fingerprint(unit, fix_moves, pins, done)
    blocked_by = [d for d in unit.file.depends_on if done[d]["status"] != CLEARED]

    reasons = [f"{plan.unfinished} Make a new plan of the whole unit."] if plan.unfinished else []
    if n := sum(q["chosen"] is None for q in questions):
        reasons.append(f"{n} new address{'es' if n > 1 else ''} could be more than one live object. Pick the right one.")
    reasons += [
        f"{c['target']} is paired with {c['source']}, but {c['sentence']}"
        + (" Correct the moved block in the code and plan again." if c["written"] else "") for c in contradictions
    ]
    for row in forced:
        if not row["pinned"] and not row["accepted"]:
            reasons.append(f"{row['live']} would still be replaced: {row['attribute']} changes and cannot be changed "
                           "on a live object. A moved block does not help here.")
    for row in gone:
        if not row["accepted"] and row["impact"] != ROUTINE:
            reasons.append(f"{row['address']} is deleted and nothing in the new version takes it over."
                           if not row["forgotten"] else
                           f"{row['address']} is dropped from the state. The object stays in AWS, unmanaged.")

    open_questions = any(q["chosen"] is None for q in questions)
    fresh = replanned.get(unit.path)
    replan = None
    upstream_open = any(done[d]["pending"] for d in unit.file.depends_on)
    needs_replan = bool(fix_moves or pins or mocks or reasons or forced or gone or upstream_open)
    if fresh == fingerprint and not blocked_by and not open_questions:
        replan = lookup(unit.path, fingerprint)
    checks = []
    if replan is not None:
        checks = verify(unit, replan, fix_moves, pins, decision.accepted, contradictions)
        reasons = [c["detail"] for c in checks if not c["ok"]]
        status = HELD if reasons else CLEARED
    elif blocked_by:
        status = WAITING
    elif reasons:
        status = HELD
    else:
        status = READY if needs_replan else CLEARED
    return base | {
        "status": status, "reasons": reasons, "blockedBy": blocked_by, "fingerprint": fingerprint,
        "stale": fresh is not None and fresh != fingerprint,
        "missingRecording": fresh == fingerprint and replan is None and not blocked_by and not open_questions,
        "canReplan": needs_replan and not open_questions and not blocked_by and fresh != fingerprint,
        "counts": counts(plan), "terraform": plan.terraform_version,
        "moves": moves, "questions": questions, "contradictions": contradictions, "forced": forced, "gone": gone,
        "routine": routine, "updates": updates, "mocks": mocks, "mockedAttributes": mocked_attributes,
        "created": [c.address for c in found.created], "pins": pins, "checks": checks,
        "replanCounts": counts(replan) if replan else None,
        "replanUpdates": _replan_updates(replan) if replan else [], "aftermath": [],
    }


def _empty() -> dict:
    return {
        "blockedBy": [], "stale": False, "missingRecording": False, "canReplan": False, "counts": None, "terraform": "",
        "moves": [], "questions": [], "contradictions": [], "forced": [], "gone": [], "routine": [], "updates": [],
        "mocks": [], "mockedAttributes": [], "created": [], "pins": {}, "checks": [], "replanCounts": None,
        "replanUpdates": [], "aftermath": [],
    }


def verify(unit: Unit, replan: Plan, moves: list[dict], pins: dict[str, Any], accepted: list[str],
           contradictions: list[dict]) -> list[dict]:
    """Checks Terraform's second plan. A prediction never clears a unit, only this does."""
    checks = []

    def check(name: str, problems: list[str], good: str) -> None:
        checks.append({"name": name, "ok": not problems, "detail": " ".join(problems) or good})

    check("The plan is complete", [replan.unfinished] if replan.unfinished else [],
          f"Terraform {replan.terraform_version} finished the plan.")
    going = replan.by_action("delete", "replace", "forget")
    real = [c for c in going if kind_of(c.type).impact != ROUTINE]
    agreed = [c for c in real if {c.address, c.previous_address} & set(accepted)]
    lost = [c for c in real if c not in agreed]
    good = "No live object is deleted or replaced."
    if agreed:
        good = f"Only what you agreed to lose goes: {', '.join(c.address for c in agreed)}."
    if len(real) < len(going):
        good += " A new revision is registered, which is routine."
    check("Nothing is deleted by surprise", [_lost(c) for c in lost], good)
    arrived = {c.address: c.previous_address for c in replan.changes}
    check("Every move arrived", [
        f"{m['to']} should come from {m['from']}, but the plan "
        + (f"moves {arrived[m['to']]} there." if arrived.get(m["to"]) else "does not move anything there.")
        for m in moves if arrived.get(m["to"]) != m["from"]
    ], f"Terraform moves {len(moves)} address{'es' if len(moves) != 1 else ''}, exactly as written.")
    left = _mocks(unit, replan)
    check("No mock values", [f"Input {m['input']} still holds the mock {m['value']}." for m in left],
          "Every input holds a real output.")
    if pins:
        check("Kept inputs are in place", [
            f"Input {k} is {json.dumps(replan.variables.get(k))}, not {json.dumps(v)}."
            for k, v in pins.items() if not _same_input(replan.variables.get(k), v)
        ], "Kept at the live value: " + ", ".join(f"{k} = {json.dumps(v)}" for k, v in pins.items()) + ".")
    check("Other units keep what they use", [
        f"{c['target']} is paired with {c['source']}, but {c['sentence']}" for c in contradictions
        if arrived.get(c["target"]) == c["source"]
    ], "No plan here shows a unit that would get a different object." if not contradictions else
       "The pairing now matches what the other units use.")
    return checks


def _lost(change: Change) -> str:
    verb = {"replace": "replaced", "forget": "dropped from the state"}.get(change.action, "deleted")
    cause = f", because {', '.join(change.replace_paths)} changes" if change.replace_paths else ""
    guard = _guard(change)
    return f"{change.address} is {verb}{cause}.{' ' + guard if guard else ''}"


def _guard(change: Change) -> str:
    """What the live object's own settings do when Terraform tries to delete it."""
    if change.before.get("deletion_protection") is True:
        return "Deletion protection is on, so the apply stops half way through this unit."
    if change.before.get("skip_final_snapshot") is True:
        return "Deletion protection is off and skip_final_snapshot is on, so no final copy is made."
    if change.type == "aws_kms_key":
        days = change.before.get("deletion_window_in_days") or 30
        return f"The key is scheduled for deletion and is gone after {days} days."
    return ""


def _row(plan: Plan, target: Change, live: str, attribute: str, before: Any, after: Any) -> dict:
    kind = kind_of(target.type)
    source = next((c for c in plan.changes if c.address == live), target)
    old, now = target.shown_pair(attribute, before, after)
    return {
        "address": target.address, "live": live, "attribute": attribute, "raw": before,
        "before": old, "after": now,
        "variable": None if attribute in target.hidden else plan.root_variable(target, attribute),
        "impact": kind.impact, "loses": kind.loses, "guard": _guard(source),
    }


def _questions(found: Match, decision: Decision, claims: dict[str, Claim], used: dict[str, list[str]]) -> list[dict]:
    chosen = {m.target: m.source for m in found.moves if m.how == "chosen"}
    out = []
    pool = {s for options in found.open.values() for s in options} | set(chosen.values())
    users = {
        s: sorted({u for h in s.handles for u in used.get(h, []) if not u.endswith(f" {s.address}")}) for s in pool
    }
    for target in sorted([*found.open, *chosen], key=lambda c: c.address):
        claim = claims.get(target.address)
        options = found.open.get(target) or [
            s for s in pool if s.type == target.type and s.provider == target.provider
        ]
        if target in chosen and chosen[target] not in options:
            options = [*options, chosen[target]]
        out.append({
            "target": target.address, "type": target.type, "impact": kind_of(target.type).impact,
            "loses": kind_of(target.type).loses,
            "chosen": chosen[target].address if target in chosen else None,
            "hint": {"source": claim.source, "sentence": claim.sentence} if claim else None,
            "options": [
                {"address": s.address, "handle": s.shown("id", s.before.get("id")),
                 "usedBy": users[s][:MAX_USERS], "moreUsers": max(0, len(users[s]) - MAX_USERS)}
                for s in sorted(options, key=lambda c: c.address)
            ],
        })
    return out


def _claims(estate: Estate, matches: dict[str, Match]) -> dict[str, dict[str, Claim]]:
    out: dict[str, dict[str, Claim]] = {}
    clash = set()
    for path, unit in estate.units.items():
        if unit.plan is None:
            continue
        for target, live in _live_pairs(unit.plan, matches[path]):
            for attribute in unit.plan.attributes(target):
                wire = unit.file.wires.get(unit.plan.root_variable(target, attribute) or "")
                value = live.before.get(attribute)
                giver = estate.units.get(wire.unit) if wire else None
                if giver is None or giver.plan is None or not isinstance(value, str):
                    continue
                source = next((c.previous_address or c.address for c in giver.plan.changes
                               if (c.action == "delete" or c.previous_address) and value in c.handles), None)
                address = _output_address(giver.plan, wire.output, wire.path)
                if source is None or address is None:
                    continue
                claim = Claim(source, f"{unit.name} asks for {wire.label}, and its live {live.address} "
                              f"uses {source} as {attribute}.", unit.path)
                slot = out.setdefault(wire.unit, {})
                if address in slot and slot[address].source != claim.source:
                    clash.add((wire.unit, address))
                slot.setdefault(address, claim)
    for giver, address in clash:
        del out[giver][address]
    return out


def _written_moves(plan: Plan) -> list[tuple[str, str]]:
    """Moves that are already in the code this plan was made from. They can be wrong too."""
    return [(c.address, c.previous_address) for c in plan.changes if c.previous_address]


def _live_pairs(plan: Plan, found: Match) -> Iterator[tuple[Change, Change]]:
    yield from ((m.target, m.source) for m in found.moves)
    yield from ((c, c) for c in plan.by_action("no-op", "update", "replace"))


def _output_address(plan: Plan, output: str, path: tuple[str, ...]) -> str | None:
    created = {c.address for c in plan.changes if c.action == "create" or c.previous_address}
    suffix = f"[{json.dumps(path[0])}]" if path else ""
    hits = {r + suffix for r in plan.output_references(output)} & created
    return hits.pop() if len(hits) == 1 else None


def _users(estate: Estate) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for unit in estate.units.values():
        for change in unit.plan.changes if unit.plan else ():
            for attribute, value in change.before.items():
                if isinstance(value, str) and value and attribute not in ("id", "arn", "name", "key_id"):
                    out.setdefault(value, []).append(f"{unit.name}: {change.address}")
    return out


def _mocks(unit: Unit, plan: Plan) -> list[dict]:
    return [
        {"input": name, "unit": wire.unit, "output": wire.label, "value": json.dumps(wire.mock).strip('"')}
        for name, wire in unit.file.wires.items()
        if wire.mock not in (None, "", [], {}) and _same_input(plan.variables.get(name), wire.mock)
    ]


def _same_input(given: Any, wanted: Any) -> bool:
    """Terragrunt hands inputs over as environment variables, so a plan can show false as "false"."""
    return given == wanted or (isinstance(given, str) and given == json.dumps(wanted))


def _holds_mock(value: Any, mocks: list[dict]) -> bool:
    text = value if isinstance(value, str) else json.dumps(value)
    return any(m["value"] in text for m in mocks)


def _fingerprint(unit: Unit, moves: list[dict], pins: dict, done: dict[str, dict]) -> str:
    """Names one exact change. It covers the units before it, because their outputs are this unit's inputs."""
    body = [unit.path, sorted([m["from"], m["to"]] for m in moves), sorted(pins.items()),
            [done[d]["fingerprint"] for d in unit.file.depends_on]]
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]


def counts(plan: Plan) -> dict[str, int]:
    actions = [c.action for c in plan.changes]
    replace = actions.count("replace")
    return {"add": actions.count("create") + replace, "change": actions.count("update"),
            "destroy": actions.count("delete") + replace}


def _replan_updates(replan: Plan) -> list[dict]:
    out = []
    for change in replan.by_action("update", "replace"):
        names = [
            k for k in change.after if k != "tags_all"
            and differs(change.before.get(k), change.after.get(k), change.unknown.get(k))
        ]
        names += [k for k, v in change.unknown.items() if v is True and k in replan.attributes(change)]
        if not names:
            out.append({"address": change.address, "action": change.action, "attribute": "(formatting only)",
                        "before": "same value", "after": "same value"})
        for name in sorted(set(names)):
            after = "known after apply" if change.unknown.get(name) is True else change.after.get(name)
            old, now = change.shown_pair(name, change.before.get(name), after)
            out.append({"address": change.address, "action": change.action, "attribute": name,
                        "before": old, "after": now})
    return out


def _aftermath(path: str, estate: Estate, out: dict[str, dict], lookup: Lookup) -> list[dict]:
    """What Terraform says about the next units when a wrong pairing is applied anyway, where that plan exists."""
    rows = []
    for later in estate.units.values():
        if path not in later.file.depends_on or not (plan := lookup(later.path, out[later.path]["fingerprint"])):
            continue
        rows += [{"unit": later.path, "sentence": _lost(c)} for c in plan.by_action("delete", "replace")
                 if kind_of(c.type).impact != ROUTINE]
    return rows


def _totals(units: dict[str, dict]) -> dict:
    destroy = sum((u["counts"] or {}).get("destroy", 0) for u in units.values())
    renamed = sum(m["leaves"] != "forced" and m["how"] == "proven" for u in units.values() for m in u["moves"])
    data = sum(m["impact"] == "data" for u in units.values() for m in u["moves"])
    data += sum(r["impact"] == "data" for u in units.values() for r in u["gone"])
    data += len({o["address"] for u in units.values() for q in u["questions"] if q["chosen"] is None
                 and kind_of(q["type"]).impact == "data" for o in q["options"]})
    return {
        "destroy": destroy, "renamed": renamed, "data": data,
        "asked": sum(len(u["questions"]) for u in units.values()),
        "openQuestions": sum(q["chosen"] is None for u in units.values() for q in u["questions"]),
        "forced": sum(len({r["live"] for r in u["forced"]}) for u in units.values()),
        "openForced": sum(len({r["live"] for r in u["forced"] if not r["pinned"] and not r["accepted"]})
                          for u in units.values()),
        "gone": sum(len(u["gone"]) for u in units.values()),
        "routine": sum(len(u["routine"]) for u in units.values()),
        "mocked": sum(bool(u["mocks"]) for u in units.values()),
        "cleared": sum(u["status"] == CLEARED for u in units.values()),
        "units": len(units),
    }
