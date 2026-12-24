from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import cached_property

import yaml

from .model import InputError, Rule, Setting, Trace
from .patterns import matches
from .terraform import read_guardrail
from .traces import parse_traces

MAX_ROUTES = 6


@dataclass
class Workspace:
    terraform: str
    label: str
    name: str
    lines: tuple[int, int]
    rules: dict[str, Rule]
    floor: dict[str, dict[str, Setting]]
    traces: list[Trace]
    requests: dict[str, dict[str, Trace]]
    left_out: list[dict]
    notes: list[str] = field(default_factory=list)
    # Outcomes by settings. It lives as long as this workspace, which is one HTTP request.
    seen: dict[tuple, dict] = field(default_factory=dict, repr=False)

    @cached_property
    def routes(self) -> list[str]:
        return sorted({t.route for t in self.traces})

    def expected(self, rid: str) -> str:
        labels = [t.label for t in self.requests[rid].values()]
        return "stop" if "stop" in labels else "unreviewed" if None in labels else "serve"

    @cached_property
    def wanted(self) -> dict[str, str]:
        return {rid: self.expected(rid) for rid in self.requests}

    def route(self, rid: str) -> str:
        return next(iter(self.requests[rid].values())).route


def _floor(text: str, rules: dict[str, Rule], notes: list[str], routes: set[str]) -> dict[str, dict[str, Setting]]:
    try:
        doc = yaml.safe_load(text) if text.strip() else {}
    except (yaml.YAMLError, RecursionError, ValueError):
        raise InputError("The security floor is not valid YAML.") from None
    if doc is None:
        doc = {}
    if not isinstance(doc, dict) or not all(isinstance(v, dict) for v in doc.values()):
        raise InputError('The security floor needs a route, or "*", with rules under it.')
    out: dict[str, dict[str, Setting]] = {}
    for route, wanted in doc.items():
        if route != "*" and str(route) not in routes:
            notes.append(f"The floor names the route {route}, which has no traces.")
        out[str(route)] = {}
        for key, value in wanted.items():
            key, rule = str(key), rules.get(str(key))
            if isinstance(value, dict | list | set):
                raise InputError(f"The floor for {key} has to be a single value.")
            # YAML 1.1 reads a bare ON or OFF as a boolean.
            value = {True: "ON", False: "OFF"}.get(value, value) if isinstance(value, bool) else value
            if rule is None:
                out[str(route)][key] = Setting(level=str(value))
            elif rule.kind == "grounding":
                if isinstance(value, bool) or not isinstance(value, int | float):
                    raise InputError(f"The floor for {key} has to be a number.")
                out[str(route)][key] = rule.check(Setting(threshold=float(value)))
            else:
                out[str(route)][key] = Setting(level=rule.check(Setting(level=str(value))).level)
    return out


def load(terraform: str, floor: str, traces: str, labels: dict[str, str | None] | None = None) -> Workspace:
    from .replay import effects

    label, name, lines, rules, notes = read_guardrail(terraform)
    for r in rules.values():
        if r.kind == "regex":
            try:
                matches(r.setting.pattern, "")
            except InputError as exc:
                raise InputError(f"{r.name}: {exc}") from None
    parsed = parse_traces(traces)
    for key, wanted in (labels or {}).items():
        if wanted not in ("serve", "stop", None):
            raise InputError("A label has to be serve, stop or empty.")
        parsed = [replace(t, label=wanted) if f"{t.request}|{t.side}" == key else t for t in parsed]
    settings = {k: r.setting for k, r in rules.items()}
    kept, left_out = [], []
    for t in parsed:
        blocked = effects(rules, settings, t).blocked_by
        if bool(blocked) != t.blocked:
            says = "blocked" if t.blocked else "let through"
            left_out.append({"request": t.request, "side": t.side,
                             "why": f"It was recorded as {says}, and this guardrail does not do that."})
        else:
            kept.append(t)
    gone = {x["request"] for x in left_out}
    kept = [t for t in kept if t.request not in gone]
    requests: dict[str, dict[str, Trace]] = {}
    for t in kept:
        sides = requests.setdefault(t.request, {})
        if any(o.route != t.route for o in sides.values()):
            raise InputError(f"{t.request} has two different routes.")
        sides[t.side] = t
    if not kept:
        raise InputError("No trace matches this guardrail, so there is nothing to replay. "
                         "Use traces recorded under the Terraform you pasted.")
    if len({t.route for t in kept}) > MAX_ROUTES:
        raise InputError(f"This demo reads up to {MAX_ROUTES} routes at a time.")
    return Workspace(terraform, label, name, lines, rules, _floor(floor, rules, notes, {t.route for t in kept}),
                     kept, requests, left_out, notes)
