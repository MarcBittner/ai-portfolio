"""Read the facts a guide can state out of the files of a Power Platform solution.

Canvas app screens come from *.pa.yaml, cloud flows from Workflows/*.json and security
roles from Role elements in XML. Each fact keeps the file and line it was read from.
"""

from __future__ import annotations

import heapq
import json
import re
import threading
import time
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field, replace

import yaml

Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
MAX_DEPTH = 80
MAX_SECONDS = 20
CLOCK = threading.local()


class UnreadableFile(ValueError):
    pass


class TooMuch(ValueError):
    pass


def start_clock() -> None:
    CLOCK.end = time.monotonic() + MAX_SECONDS


def tick() -> None:
    """Visitors take turns, so no single check may hold the turn for long."""
    if time.monotonic() > getattr(CLOCK, "end", float("inf")):
        raise TooMuch(f"This check took more than {MAX_SECONDS} seconds and was stopped. "
                      "Try fewer guides or a smaller solution.")


@dataclass(frozen=True)
class Fact:
    id: str
    kind: str  # screen button field option text required threshold duration approver privilege
    value: object
    name: str
    where: str
    screen: str = ""
    flow: str = ""
    path: str = ""
    line: int = 0
    order: int = 0
    words: frozenset[str] = frozenset()
    extra: dict = field(default_factory=dict, compare=False, hash=False)


@dataclass
class Snapshot:
    """What one version of the solution says."""

    files: dict[str, str]
    facts: dict[str, Fact] = field(default_factory=dict)
    # Formulas and flow steps no fact explains: id -> (title, comparable text, path, line, place)
    behaviour: dict[str, tuple] = field(default_factory=dict)
    layout: dict[str, tuple] = field(default_factory=dict)
    parts: set[str] = field(default_factory=set)


STOP_WORDS = (
    "a an the of to for if is are and or in on with by be it that this when than more over less "
    "check needed need start wait approval approve request purchase amount total day app at from "
    "as any new form body cr1 input value text card label screen flow step your you"
)
STOP = set(STOP_WORDS.split())


def stem(word: str) -> str:
    word = word.lower()
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    return word[:-1] if word.endswith("s") and not word.endswith("ss") and len(word) > 3 else word


def words(*texts: str) -> frozenset[str]:
    found = (stem(w) for t in texts for w in re.findall(r"[A-Za-z][a-z]+|[A-Z]{2,}", t))
    return frozenset(w for w in found if w not in STOP)


def norm(label: str) -> str:
    return re.sub(r"\s+", " ", label).strip(" :*….").casefold()


def readable(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[_-]+", " ", name)).strip()


# --- canvas app -----------------------------------------------------------------------------

LITERAL = re.compile(r'^\s*"((?:[^"]|"")*)"\s*$')
FX_LIMIT = re.compile(r"(?<![<>=])(>=|<=|>|<)\s*(\d[\d,]*(?:\.\d+)?)(?![\w.])")
LAYOUT = re.compile(
    r"^(X|Y|Z|ZIndex|Width|Height|Fill|Color|Size|Font\w*|Align\w*|Border\w*|Padding\w*|Radius\w*"
    r"|Hover\w*|Pressed\w*|Disabled\w*|Layout\w*|LineHeight|Template\w*|Focused\w*|Chevron\w*"
    r"|DropShadow|TabIndex|FillPortions|Selection\w*)$"
)
LIMIT_PROPS = {"Visible", "DisplayMode", "Required", "OnSelect", "Valid"}
OPS = {">": "gt", ">=": "gte", "<": "lt", "<=": "lte"}


def literal(formula: str | None) -> str | None:
    m = LITERAL.match(formula.lstrip("=")) if formula else None
    return m.group(1).replace('""', '"') if m else None


def _compose(path: str, text: str) -> yaml.Node | None:
    try:
        depth = 0
        for event in yaml.parse(text, Loader=Loader):
            if isinstance(event, yaml.AliasEvent):
                raise UnreadableFile(f"{path}: YAML aliases are not part of app source files.")
            if isinstance(event, yaml.MappingStartEvent | yaml.SequenceStartEvent):
                depth += 1
                if depth > MAX_DEPTH:
                    raise UnreadableFile(f"{path}: nested too deeply to be an app source file.")
            elif isinstance(event, yaml.MappingEndEvent | yaml.SequenceEndEvent):
                depth -= 1
        return yaml.compose(text, Loader=Loader)
    except yaml.MarkedYAMLError as e:
        mark = e.problem_mark or e.context_mark
        line = mark.line + 1 if mark else 1
        raise UnreadableFile(f"{path}, line {line}: {e.problem or 'not valid YAML'}.") from e
    except yaml.YAMLError as e:
        raise UnreadableFile(f"{path}, line 1: contains characters YAML does not allow.") from e


def _items(node: yaml.Node | None) -> list[tuple[str, yaml.Node, int]]:
    if not isinstance(node, yaml.MappingNode):
        return []
    return [(str(k.value), v, k.start_mark.line + 1) for k, v in node.value]


def _get(node: yaml.Node | None, key: str) -> yaml.Node | None:
    return next((v for k, v, _ in _items(node) if k == key), None)


def _props(node: yaml.Node) -> dict[str, tuple[str, int]]:
    return {k: (v.value.strip(), line) for k, v, line in _items(_get(node, "Properties"))
            if isinstance(v, yaml.ScalarNode)}


def _controls(node: yaml.Node | None) -> Iterator[tuple[str, yaml.Node, int]]:
    children = _get(node, "Children")
    if isinstance(children, yaml.SequenceNode):
        for child in children.value:
            yield from _items(child)


def _role(control: str) -> str:
    c = control.lower()
    if "button" in c or "link" in c or "icon" in c:
        return "button"
    if "datacard" in c or "input" in c or "checkbox" in c or "toggle" in c or "combobox" in c:
        return "field"
    return "text"


def read_app(snap: Snapshot, app: str, path: str, text: str) -> None:
    root = _compose(path, text)
    if root is None:
        return
    if not isinstance(root, yaml.MappingNode):
        raise UnreadableFile(f"{path}, line 1: expected a Screens section.")
    for screen, node, line in _items(_get(root, "Screens")):
        base = f"app:{app}|{screen}"
        where = f"{screen} screen"
        snap.facts[base] = Fact(base, "screen", screen, screen, where, screen, path=path, line=line)
        props = _props(node)
        _other_props(snap, base, screen, screen, props, path, {})
        _walk(snap, node, base, screen, path, screen)


def _walk(snap, node, base, screen, path, parent) -> None:
    for name, ctrl, line in _controls(node):
        props = _props(ctrl)
        if props.get("Visible", ("", 0))[0].replace(" ", "").lower() == "=false":
            continue
        kind_node = _get(ctrl, "Control")
        role = _role(kind_node.value if isinstance(kind_node, yaml.ScalarNode) else "")
        cid = f"{base}|{name}"
        order = line
        where = f"{screen} screen"
        shared = {"screen": screen, "path": path, "order": order}
        key = next((k for k in ("DisplayName", "Text", "Label") if literal(
            props.get(k, ("",))[0]) is not None), None)
        shown = literal(props[key][0]) if key else None
        explained = {}
        if shown and shown.strip():
            nav = re.search(r"Navigate\(\s*(?:'([^']+)'|(\w+))", props.get("OnSelect", ("",))[0])
            explained[key] = '""'
            snap.facts[f"{cid}|label"] = Fact(
                f"{cid}|label", role, shown.strip(), shown.strip(), where, line=props[key][1],
                extra={"to": (nav.group(1) or nav.group(2)) if nav else "", "control": name},
                **shared)
        label = shown or readable(name)
        required = props.get("Required", ("",))[0].replace(" ", "").lower()
        if required in ("=true", "=false") and role == "field":
            explained["Required"] = "?"
            snap.facts[f"{cid}|required"] = Fact(
                f"{cid}|required", "required", required == "=true", label, where,
                line=props["Required"][1], **shared)
        options = props.get("Items", ("", 0))
        if re.fullmatch(r'=\s*\[\s*"(?:[^"]|"")*"(?:\s*,\s*"(?:[^"]|"")*")*\s*\]', options[0]):
            explained["Items"] = "[]"
            for i, m in enumerate(re.findall(r'"((?:[^"]|"")*)"', options[0])):
                option = m.replace('""', '"')
                fid = f"{cid}|option:{norm(option)}"
                snap.facts[fid] = Fact(fid, "option", option, option, where, line=options[1],
                                       extra={"control": cid, "index": i}, **shared)
        for prop in LIMIT_PROPS & props.keys():
            formula, at = props[prop]
            found = [m for m in FX_LIMIT.finditer(formula)
                     if float(m.group(2).replace(",", "")) >= 100]
            for i, m in enumerate(found):
                fid = f"{cid}|{prop}:limit{i}"
                value = (OPS[m.group(1)], float(m.group(2).replace(",", "")))
                snap.facts[fid] = Fact(fid, "threshold", value, f"{label} rule", where, line=at,
                                       words=words(label, name), **shared)
            if found:
                explained[prop] = FX_LIMIT.sub("?", formula)
        # A control inside a control that is already named is described by that name.
        title = parent if role == "text" and not shown and parent != screen else label
        _other_props(snap, cid, screen, title, props, path, explained, name, line)
        _walk(snap, ctrl, base, screen, path, label if shown else parent)


def _other_props(snap, cid, screen, title, props, path, explained, name="", line=0) -> None:
    for prop, (formula, at) in props.items():
        entry = (title, explained.get(prop, formula), path, at, screen, name or screen)
        if LAYOUT.match(prop):
            snap.layout[f"{cid}|{prop}"] = entry
        else:
            snap.behaviour[f"{cid}|{prop}"] = entry


# --- cloud flows ----------------------------------------------------------------------------

FLOW_OPS = {"greater": "gt", "greaterorequals": "gte", "less": "lt", "lessorequals": "lte"}
FLIP = {"gt": "lt", "gte": "lte", "lt": "gt", "lte": "gte"}
NEGATE = {"gt": "lte", "gte": "lt", "lt": "gte", "lte": "gt"}
ISO = re.compile(r"^P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?)?$")
UNIT_HOURS = {"hour": 1, "day": 24, "week": 168}


def _hours(iso: object) -> float | None:
    m = ISO.match(iso) if isinstance(iso, str) else None
    if not m or not any(m.groups()):
        return None
    w, d, h, mi = (int(x or 0) for x in m.groups())
    return w * 168 + d * 24 + h + mi / 60


def _number(x: object) -> float | None:
    if isinstance(x, bool):
        return None
    if isinstance(x, int | float):
        return float(x)
    if isinstance(x, str) and re.fullmatch(r"\s*\d[\d,]*(\.\d+)?\s*", x):
        return float(x.replace(",", ""))
    return None


def _subject(x: object) -> str:
    m = re.search(r"\[?'(?:body/)?([^']+)'\]?\s*\]?\)?$", str(x))
    return readable(m.group(1)) if m else ""


def _limits(expr: object, negate: bool = False) -> Iterator[tuple[str, float, str]]:
    """Every comparison of something with a fixed number, as (operator, number, subject)."""
    if isinstance(expr, str):
        pattern = r"(greaterOrEquals|greater|lessOrEquals|less)\(([^,]+),\s*(\d+(?:\.\d+)?)\s*\)"
        for op, left, num in re.findall(pattern, expr):
            found = FLOW_OPS[op.lower()]
            yield found, float(num), _subject(left)
    elif isinstance(expr, list):
        for e in expr:
            yield from _limits(e, negate)
    elif isinstance(expr, dict):
        for op, args in expr.items():
            if op.lower() == "not":
                yield from _limits(args, not negate)
            elif op.lower() in FLOW_OPS and isinstance(args, list) and len(args) == 2:
                left, right = _number(args[0]), _number(args[1])
                if (left is None) == (right is None):
                    continue
                found = FLOW_OPS[op.lower()]
                if right is None:
                    found, right, args = FLIP[found], left, args[::-1]
                yield NEGATE[found] if negate else found, right, _subject(args[0])
            else:
                yield from _limits(args, negate)


def _is_approval(action: dict) -> bool:
    host = (action.get("inputs") or {}).get("host") if isinstance(
        action.get("inputs"), dict) else None
    return isinstance(host, dict) and "approval" in str(host.get("operationId", "")).lower()


def _assigned(action: dict) -> str:
    params = action["inputs"].get("parameters") or {}
    return next((str(v) for k, v in params.items() if k.lower().endswith("assignedto")), "")


def approvers(name: str, action: dict) -> list[str]:
    """People-readable approvers: from the mailbox name, or the step name when it is computed."""
    assigned = _assigned(action)
    parts = [p.strip() for p in assigned.split(";") if p.strip()]
    if parts and all(re.fullmatch(r"[^@\s]+@[^@\s]+", p) and "(" not in p for p in parts):
        return [re.sub(r"[._-]+", " ", p.split("@")[0]).title() for p in parts]
    noise = r"\b(start|and|wait|for|an|approval|request|of|the|get)\b"
    return [re.sub(r"\s+", " ", re.sub(noise, "", readable(name), flags=re.I)).strip()
            or readable(name)]


def _line(text: str, name: str, *then: str) -> int:
    """Line of an action, or of the first of `then` found below it."""
    start = text.find(f"{json.dumps(name)}:")
    if start < 0:
        return 1
    for t in then:
        at = text.find(t, start)
        if at >= 0:
            return text.count("\n", 0, at) + 1
    return text.count("\n", 0, start) + 1


def read_flow(snap: Snapshot, path: str, text: str) -> None:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise UnreadableFile(f"{path}, line {e.lineno}: {e.msg}.") from e
    except RecursionError as e:
        raise UnreadableFile(f"{path}: nested too deeply to be a flow.") from e
    definition = data
    for key in ("properties", "definition"):
        if isinstance(definition, dict) and isinstance(definition.get(key), dict):
            definition = definition[key]
    if not isinstance(definition, dict) or not isinstance(definition.get("actions"), dict):
        raise UnreadableFile(f"{path}: has no flow definition with actions.")
    file_name = re.sub(r"-[0-9A-Fa-f]{8}-[0-9A-Fa-f-]{27}$", "", path.split("/")[-1][:-5])
    flow = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", readable(file_name))
    base = f"flow:{flow}"
    try:
        for name, trig in (definition.get("triggers") or {}).items():
            snap.behaviour[f"{base}|trigger:{name}"] = (
                readable(name), _comparable(trig), path, _line(text, name), flow, name)
        _actions(snap, definition["actions"], base, flow, path, text, [0], 0)
    except RecursionError as e:
        raise UnreadableFile(f"{path}: nested too deeply to be a flow.") from e
    except (AttributeError, TypeError, KeyError) as e:
        raise UnreadableFile(f"{path}: a step does not have the shape of a flow action.") from e


def _comparable(action: dict) -> str:
    own = {k: v for k, v in action.items()
           if k not in ("actions", "else", "cases", "default", "metadata", "runAfter", "limit")}
    own["after"] = sorted({s for v in (action.get("runAfter") or {}).values() for s in v})
    return json.dumps(own, sort_keys=True, indent=1)


def _ordered(actions: dict) -> list[str]:
    """Steps in the order they run. Steps that could run at the same time keep file order."""
    names = list(actions)
    place = {n: i for i, n in enumerate(names)}
    waits = {n: {p for p in (actions[n].get("runAfter") or {}) if p in place} for n in names}
    next_up: dict[str, list[str]] = {}
    for n, before in waits.items():
        for p in before:
            next_up.setdefault(p, []).append(n)
    ready = [place[n] for n in names if not waits[n]]
    left = dict.fromkeys(names)
    done: list[str] = []
    while left:
        # A cycle cannot be saved in the designer; fall back to file order if one is pasted.
        name = names[heapq.heappop(ready)] if ready else next(iter(left))
        if name not in left:
            continue
        del left[name]
        done.append(name)
        for n in next_up.get(name, []):
            waits[n].discard(name)
            if not waits[n] and n in left:
                heapq.heappush(ready, place[n])
    return done


def _actions(snap, actions, base, flow, path, text, counter, depth) -> None:
    if depth > MAX_DEPTH:
        raise UnreadableFile(f"{path}: nested too deeply to be a flow.")
    for name in _ordered(actions):
        tick()
        action = actions[name]
        counter[0] += 1
        aid = f"{base}|{name}"
        shared = {"flow": flow, "path": path, "order": counter[0]}
        where = f"{flow} flow, step {readable(name)}"
        masked = json.loads(json.dumps(action))
        if _is_approval(action):
            for i, who in enumerate(approvers(name, action)):
                fid = f"{aid}|approver{i or ''}"
                snap.facts[fid] = Fact(
                    fid, "approver", who, who, where, words=words(name, who),
                    line=_line(text, name, 'assignedTo"', "assignedTo"), **shared)
            for key in list(masked["inputs"].get("parameters") or {}):
                if key.lower().endswith("assignedto"):
                    masked["inputs"]["parameters"][key] = "?"
            hours = _hours((action.get("limit") or {}).get("timeout"))
            if hours:
                fid = f"{aid}|timeout"
                who = approvers(name, action)[0]
                snap.facts[fid] = Fact(fid, "duration", hours, f"{who} time limit", where,
                                       line=_line(text, name, '"timeout"'),
                                       words=words(name, who), **shared)
        elif action.get("type") == "Wait":
            interval = (action.get("inputs") or {}).get("interval") or {}
            unit = UNIT_HOURS.get(str(interval.get("unit", "")).lower())
            count = _number(interval.get("count"))
            if unit and count:
                fid = f"{aid}|wait"
                after = [n for n, a in actions.items() if name in (a.get("runAfter") or {})]
                snap.facts[fid] = Fact(
                    fid, "duration", count * unit, readable(name), where,
                    line=_line(text, name, '"count"'), words=words(name, flow, *after), **shared)
                masked["inputs"]["interval"] = "?"
        found = list(_limits(action.get("expression"))) if action.get("type") in (
            "If", "Until") else []
        yes = action.get("actions") or {}
        no = (action.get("else") or {}).get("actions") or {}
        branch = yes
        who = [w for n, a in yes.items() if _is_approval(a) for w in approvers(n, a)]
        if len(found) == 1 and not who:
            who = [w for n, a in no.items() if _is_approval(a) for w in approvers(n, a)]
            if who:  # "if 5,000 or less, do nothing, else ask" is a rule for more than 5,000
                op, value, subject = found[0]
                found, branch = [(NEGATE[op], value, subject)], no
        for i, (op, value, subject) in enumerate(found):
            fid = f"{aid}|limit{i}"
            needle = str(int(value)) if value == int(value) else str(value)
            snap.facts[fid] = Fact(
                fid, "threshold", (op, value), f"{who[0]} limit" if who else readable(name),
                where, line=_line(text, name, needle),
                words=words(name, subject, *who, *branch), **shared)
        if found:
            masked["expression"] = re.sub(
                r"greaterOrEquals|greater|lessOrEquals|less|\b\d+(\.\d+)?\b", "?",
                json.dumps(masked["expression"]))
        snap.behaviour[f"{aid}|step"] = (
            readable(name), _comparable(masked), path, _line(text, name), flow, name)
        for part in (yes, no,
                     (action.get("default") or {}).get("actions") or {},
                     *((c.get("actions") or {}) for c in (action.get("cases") or {}).values())):
            _actions(snap, part, base, flow, path, text, counter, depth + 1)


# --- security roles -------------------------------------------------------------------------

PRIV = re.compile(r"^prv(AppendTo|Append|Assign|Create|Delete|Read|Share|Write)(\w+)$")


def table_name(schema: str) -> str:
    bare = re.sub(r"^[a-z][a-z0-9]*_", "", schema)
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", bare).lower()


def read_roles(snap: Snapshot, path: str, text: str) -> None:
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise UnreadableFile(f"{path}: document type declarations are not accepted.")
    try:
        root = ET.fromstring(text.lstrip("\ufeff").encode())
    except ET.ParseError as e:
        raise UnreadableFile(f"{path}, line {e.position[0]}: not valid XML.") from e
    shown = {}
    for entity in root.iter("Entity"):
        name = entity.find("Name")
        if name is not None and name.text and name.get("LocalizedName"):
            shown[name.text.lower()] = name.get("LocalizedName").lower()
    for role in root.iter("Role"):
        name = role.get("name") or role.findtext("Name") or ""
        if not name:
            continue
        rid = f"role:{name}"
        start = max(text.find(f'name="{name}"'), 0)
        at = text.count("\n", 0, start) + 1
        snap.facts[rid] = Fact(rid, "role", name, name, f"{name} role", path=path, line=at)
        for priv in role.iter("RolePrivilege"):
            m = PRIV.match(priv.get("name") or "")
            if not m or m.group(1).startswith("Append"):
                continue
            table = shown.get(m.group(2).lower()) or table_name(m.group(2))
            fid = f"{rid}|{m.group(1)}|{table}"
            pos = text.find(f'"{priv.get("name")}"', start)
            snap.facts[fid] = Fact(
                fid, "privilege", priv.get("level") or "Basic", name, f"{name} role", path=path,
                line=text.count("\n", 0, max(pos, 0)) + 1,
                extra={"verb": m.group(1), "table": table})


# --- one version ----------------------------------------------------------------------------

APP_PATH = re.compile(r"(?:^|/)([^/]+)/(?:Other/)?Src/[^/]+\.pa\.yaml$", re.I)


def read(files: dict[str, str]) -> Snapshot:
    snap = Snapshot(files)
    apps = {m.group(1) for p in files if (m := APP_PATH.search(p))}
    for path, text in files.items():
        low = path.lower()
        if low.endswith(".pa.yaml") and not low.endswith("_editorstate.pa.yaml"):
            m = APP_PATH.search(path)
            read_app(snap, m.group(1) if m and len(apps) > 1 else "", path, text)
            snap.parts.add("app screens")
        elif low.endswith(".json"):
            read_flow(snap, path, text)
            snap.parts.add("flows")
        elif low.endswith(".xml"):
            before = len(snap.facts)
            read_roles(snap, path, text)
            if len(snap.facts) > before:
                snap.parts.add("security roles")
    return snap


PART_OF = {"app": "app screens", "flow": "flows", "role": "security roles"}


def carry_over(old: Snapshot, new: Snapshot) -> list[str]:
    """A patch export holds only some parts. A missing part is unchanged, not deleted."""
    missing = sorted(old.parts - new.parts)
    for part in missing:
        for name in ("facts", "behaviour", "layout"):
            mine, theirs = getattr(new, name), getattr(old, name)
            mine.update({k: v for k, v in theirs.items() if PART_OF[k.split(":")[0]] == part})
        new.parts.add(part)
    paths = {f.path for f in new.facts.values()} | {b[2] for b in new.behaviour.values()}
    new.files = new.files | {p: t for p, t in old.files.items()
                             if p in paths and p not in new.files}
    return missing


def align(old: Snapshot, new: Snapshot) -> None:
    """Give a renamed screen, option or approval step the id it had, so it reads as a change."""
    renames: dict[str, str] = {}

    def controls(snap: Snapshot, screen: str) -> set[str]:
        return {k.split("|")[2] for k in snap.behaviour if k.startswith(screen + "|")
                and k.count("|") > 2}

    gone = [f.id for f in old.facts.values() if f.kind == "screen" and f.id not in new.facts]
    came = [f.id for f in new.facts.values() if f.kind == "screen" and f.id not in old.facts]
    for a in gone:
        mine = controls(old, a)
        best = max(came, key=lambda b: len(mine & controls(new, b)), default=None)
        if best and mine and len(mine & controls(new, best)) * 2 >= len(mine):
            renames[best] = a
            came.remove(best)

    def slots(facts: dict[str, Fact], other: dict[str, Fact], kind: str) -> dict:
        out: dict[tuple, list[Fact]] = {}
        for f in facts.values():
            if f.kind == kind and f.id not in other and (kind == "option" or f.flow):
                slot = ((f.extra["control"], f.extra["index"]) if kind == "option"
                        else (f.flow,))
                out.setdefault(slot, []).append(f)
        return out

    for kind in ("option", "approver", "threshold"):
        before, after = slots(old.facts, new.facts, kind), slots(new.facts, old.facts, kind)
        for slot, was in before.items():
            now = after.get(slot, [])
            if len(was) == len(now) == 1:
                a, b = was[0].id, now[0].id
                if kind != "option":  # the whole step moves, with its time limit
                    a, b = a.rsplit("|", 1)[0], b.rsplit("|", 1)[0]
                renames[b] = a

    def renamed(key: str) -> str:
        for b, a in renames.items():
            if key == b or key.startswith(b + "|"):
                return a + key[len(b):]
        return key

    if renames:
        new.facts = {renamed(k): replace(f, id=renamed(k)) for k, f in new.facts.items()}
        new.behaviour = {renamed(k): v for k, v in new.behaviour.items()}
        new.layout = {renamed(k): v for k, v in new.layout.items()}
