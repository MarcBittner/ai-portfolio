"""A Sigma-style rule subset over events with normalized (ECS) field names."""

import fnmatch
import ipaddress
import re
from datetime import datetime, timedelta

import yaml

MAX_RULE_CHARS = 12_000


class RuleError(ValueError):
    pass


class _NoAliasLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        # Aliases let a few lines expand without limit.
        if self.check_event(yaml.events.AliasEvent):
            raise RuleError("YAML aliases are not allowed")
        return super().compose_node(parent, index)


def load_rule(text: str) -> dict:
    if len(text) > MAX_RULE_CHARS:
        raise RuleError(f"rule is longer than {MAX_RULE_CHARS} characters")
    try:
        rule = yaml.load(text, Loader=_NoAliasLoader)
    except (yaml.YAMLError, RecursionError) as exc:
        raise RuleError(f"YAML does not parse: {exc}") from exc
    if not isinstance(rule, dict) or not isinstance(rule.get("detection"), dict):
        raise RuleError("a rule needs a 'detection' mapping")
    detection = rule["detection"]
    if not isinstance(detection.get("condition", ""), str):
        raise RuleError("'condition' must be text")
    for name, selection in detection.items():
        if name == "condition":
            continue
        if not isinstance(selection, dict) or not selection:
            raise RuleError(f"selection '{name}' must be a mapping of field: value")
        for key in selection:
            for modifier in str(key).split("|")[1:]:
                if modifier not in MODIFIERS:
                    raise RuleError(f"modifier '{modifier}' is not supported")
    return rule


def _text(value) -> str:
    return str(value).lower()


def _in_network(actual, network) -> bool:
    try:
        return ipaddress.ip_address(str(actual)) in ipaddress.ip_network(str(network), strict=False)
    except ValueError:
        return False


def _number(actual, expected, op) -> bool:
    try:
        return op(float(actual), float(expected))
    except (TypeError, ValueError):
        return False


MODIFIERS = {
    "contains": lambda a, e: _text(e) in _text(a),
    "startswith": lambda a, e: _text(a).startswith(_text(e)),
    "endswith": lambda a, e: _text(a).endswith(_text(e)),
    "cidr": _in_network,
    "gte": lambda a, e: _number(a, e, lambda x, y: x >= y),
    "lt": lambda a, e: _number(a, e, lambda x, y: x < y),
    "all": None,
}


def _equals(actual, expected) -> bool:
    if isinstance(expected, str) and "*" in expected:
        return re.match(fnmatch.translate(expected.lower()), _text(actual)) is not None
    return _text(actual) == _text(expected)


def _match_selection(selection: dict, event: dict) -> bool:
    for key, expected in selection.items():
        field, *modifiers = str(key).split("|")
        if field not in event:
            return False
        compare = next((MODIFIERS[m] for m in modifiers if m != "all"), _equals)
        values = expected if isinstance(expected, list) else [expected]
        combine = all if "all" in modifiers else any
        if not combine(compare(event[field], v) for v in values):
            return False
    return True


def matches(detection: dict, condition: str, event: dict) -> bool:
    """Evaluate a condition such as 'sel and not 1 of filter_*'."""
    tokens = re.findall(r"\(|\)|[\w*]+", condition)
    if len(tokens) > 60:
        raise RuleError("condition is too long")
    position = 0

    def peek():
        return tokens[position] if position < len(tokens) else None

    def take():
        nonlocal position
        token = peek()
        if token is None:
            raise RuleError(f"condition ends early: '{condition}'")
        position += 1
        return token

    def named(pattern):
        names = [n for n in detection if n != "condition" and fnmatch.fnmatchcase(n, pattern)]
        if not names:
            raise RuleError(f"condition names '{pattern}', which is not a selection")
        return [_match_selection(detection[n], event) for n in names]

    def term():
        token = take()
        if token == "not":
            return not term()
        if token == "(":
            value = either()
            if take() != ")":
                raise RuleError("unbalanced brackets in condition")
            return value
        if token in ("1", "all") and peek() == "of":
            take()
            results = named(take())
            return any(results) if token == "1" else all(results)
        return named(token)[0]

    def both():
        value = term()
        while peek() == "and":
            take()
            value = term() and value
        return value

    def either():
        value = both()
        while peek() == "or":
            take()
            value = both() or value
        return value

    result = either()
    if peek() is not None:
        raise RuleError(f"cannot read condition near '{peek()}'")
    return result


def when(event: dict) -> datetime:
    return datetime.fromisoformat(str(event["@timestamp"]))


def _span(text: str) -> timedelta:
    found = re.fullmatch(r"(\d{1,4})([smhd])", str(text))
    if not found:
        raise RuleError("timespan looks like 90s, 10m, 1h or 1d")
    unit = {"s": "seconds", "m": "minutes", "h": "hours", "d": "days"}[found[2]]
    return timedelta(**{unit: int(found[1])})


def kind(rule: dict) -> str:
    if "correlation" in rule:
        return "multi-stage correlation"
    if "novelty" in rule:
        return "novelty against a baseline"
    return "single event"


def run(rule: dict, events: list[dict], baseline: list[dict] = ()) -> list[dict]:
    """Return alerts, each with the ids of the events that caused it."""
    detection = rule["detection"]
    events = sorted(events, key=when)
    try:
        if "correlation" in rule:
            return _correlate(detection, rule["correlation"], events)
        condition = detection.get("condition") or "selection"
        hits = [e for e in events if matches(detection, condition, e)]
        if "novelty" in rule:
            field = rule["novelty"]["field"]
            seen = {e.get(field) for e in baseline if matches(detection, condition, e)}
            first = []
            for event in hits:
                if event.get(field) not in seen:
                    seen.add(event.get(field))
                    first.append(event)
            hits = first
        return [{"at": e["@timestamp"], "events": [e["id"]], "entity": _entity(e)} for e in hits]
    except (KeyError, TypeError) as exc:
        raise RuleError(f"rule is missing or misuses {exc}") from exc


def _entity(event: dict) -> str:
    return " / ".join(str(event[f]) for f in ("host.name", "user.name", "source.ip") if f in event)


def _correlate(detection: dict, spec: dict, events: list[dict]) -> list[dict]:
    """Stages happen in order, for the same group, inside one timespan."""
    span = _span(spec["timespan"])
    group_by = list(spec["group-by"])
    stages = list(spec["stages"])[:4]
    if not stages or not group_by:
        raise RuleError("a correlation needs group-by and stages")
    groups: dict[tuple, list[dict]] = {}
    for event in events:
        if all(f in event for f in group_by):
            groups.setdefault(tuple(str(event[f]) for f in group_by), []).append(event)
    alerts = []
    for key, group in groups.items():
        used: set[str] = set()
        for start, first in enumerate(group):
            if first["id"] in used or not matches(detection, stages[0]["match"], first):
                continue
            window = [e for e in group[start:] if when(e) - when(first) <= span]
            chain, cursor = [], 0
            for stage in stages:
                need, distinct = int(stage.get("at_least", 1)), stage.get("distinct")
                found, values = [], set()
                while cursor < len(window) and len(values) < need:
                    event = window[cursor]
                    cursor += 1
                    if matches(detection, stage["match"], event):
                        found.append(event)
                        values.add(event.get(distinct) if distinct else event["id"])
                if len(values) < need:
                    break
                chain += found
            else:
                ids = [e["id"] for e in chain]
                used.update(ids)
                alerts.append({"at": chain[-1]["@timestamp"], "events": ids, "entity": " / ".join(key)})
    return alerts


def lucene(rule: dict) -> str:
    """The per-event part as a Lucene query, for search in Graylog or OpenSearch."""

    def escape(value) -> str:
        return re.sub(r'([+\-!(){}\[\]^"~?:\\/ &|])', r"\\\1", str(value))

    def clause(key, value) -> str:
        field, *modifiers = str(key).split("|")
        values = value if isinstance(value, list) else [value]
        parts = []
        for item in values:
            if "cidr" in modifiers:
                parts.append(f'{field}:"{item}"')
            elif "gte" in modifiers:
                parts.append(f"{field}:>={item}")
            elif "lt" in modifiers:
                parts.append(f"{field}:<{item}")
            else:
                text = "*".join(escape(p) for p in str(item).split("*"))
                head = "*" if {"contains", "endswith"} & set(modifiers) else ""
                tail = "*" if {"contains", "startswith"} & set(modifiers) else ""
                parts.append(f"{field}:{head}{text}{tail}")
        joined = (" AND " if "all" in modifiers else " OR ").join(parts)
        return f"({joined})" if len(parts) > 1 else joined

    detection = rule["detection"]
    selections = {
        name: "(" + " AND ".join(clause(k, v) for k, v in sel.items()) + ")"
        for name, sel in detection.items()
        if name != "condition"
    }

    def expand(token: str) -> str:
        quantifier, pattern = token.split(" of ")
        names = [v for n, v in selections.items() if fnmatch.fnmatchcase(n, pattern)]
        return "(" + (" OR " if quantifier == "1" else " AND ").join(names) + ")"

    def render(condition: str) -> str:
        out = []
        for token in re.findall(r"1 of [\w*]+|all of [\w*]+|\(|\)|\w+", condition):
            if token in ("and", "or", "not"):
                out.append(token.upper())
            elif token in "()":
                out.append(token)
            elif " of " in token:
                out.append(expand(token))
            else:
                out.append(selections.get(token, token))
        return " ".join(out)

    if "correlation" in rule:
        return "\n".join(
            f"stage {i}: {render(stage['match'])}" for i, stage in enumerate(rule["correlation"]["stages"], 1)
        )
    return render(detection.get("condition") or "selection")
