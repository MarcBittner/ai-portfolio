"""Read Nomad jobspecs and say what a change does to allocations that are already running.

The replace and in-place lists below are not from memory: scripts/record_nomad.py asks a real
Nomad server, and tests/test_against_nomad.py compares every recorded answer with this file.
"""

import re
from dataclasses import dataclass, field

import hcl2

MAX_CHARS = 60_000
TASK_IN_PLACE = {"kill_timeout", "kill_signal", "shutdown_delay", "leader", "logs", "restart",
                 "constraint", "affinity", "service"}
GROUP_IN_PLACE = {"restart", "constraint", "affinity", "spread", "service", "update", "reschedule",
                  "migrate", "disconnect", "scaling", "count"}
JOB_IN_PLACE = {"constraint", "affinity", "spread", "update", "datacenters", "priority", "reschedule", "migrate"}
MEASURED_REPLACE = {"driver", "config", "env", "meta", "user", "template", "artifact", "cpu", "memory", "memory_max",
                    "cores", "device", "identity", "ephemeral_disk", "network", "task"}
MAPS = {"config", "env", "meta"}
SAME_JOB = ("region", "namespace", "id")


class InputError(ValueError):
    """Something the reader typed that the gate cannot work with."""


@dataclass
class Task:
    name: str
    body: dict

    @property
    def resources(self) -> dict:
        return one(self.body.get("resources"))

    @property
    def gpus(self) -> int:
        total = 0
        for name, body in _labelled(blocks(self.resources, "device"), "device", repeat=True):
            if "gpu" in name.lower():
                total += whole(body.get("count", 1), f'device "{name}" count')
        return total

    @property
    def kill_timeout(self) -> float:
        return seconds(self.body.get("kill_timeout", "5s"), "kill_timeout")

    @property
    def kill_signal(self) -> str:
        """The signal the process gets first. Docker sends SIGTERM by default, Nomad's executor SIGINT."""
        default = "SIGTERM" if self.body.get("driver") in ("docker", "podman") else "SIGINT"
        return signal_name(self.body.get("kill_signal") or default)


@dataclass
class Group:
    name: str
    body: dict
    tasks: dict[str, Task]
    update: dict
    constraints: list[dict]

    @property
    def count(self) -> int:
        return whole(self.body.get("count", 1), f'count of group "{self.name}"')

    @property
    def main(self) -> Task:
        """The task that does the simulating: the one with the GPUs, else the first."""
        return max(self.tasks.values(), key=lambda t: t.gpus)

    @property
    def ask(self) -> dict:
        ask = {"cpu": 0, "memory": 0, "gpus": 0}
        for task in self.tasks.values():
            ask["cpu"] += whole(task.resources.get("cpu", 100), "cpu")
            ask["memory"] += whole(task.resources.get("memory", 300), "memory")
            ask["gpus"] += task.gpus
        return ask


@dataclass
class Spec:
    name: str
    body: dict
    groups: dict[str, Group]
    notes: list[str] = field(default_factory=list)

    @property
    def type(self) -> str:
        return self.body.get("type", "service")

    @property
    def datacenters(self) -> list[str]:
        return self.body.get("datacenters", ["*"])

    @property
    def dispatched(self) -> bool:
        return "parameterized" in self.body or "periodic" in self.body


@dataclass
class Change:
    group: str | None
    field: str
    before: str
    after: str
    effect: str  # "replace", "in-place", "stop", "add" or "other-job"
    measured: bool = True


UNITS = {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}


def seconds(value, what: str) -> float:
    text = str(value).strip()
    parts = re.findall(r"(\d+(?:\.\d+)?)(ms|[smhd])", text)
    if not parts or "".join(a + b for a, b in parts) != text:
        raise InputError(f'{what} is "{text}". Write a duration such as 30s, 10m or 1h30m.')
    return sum(float(a) * UNITS[b] for a, b in parts)


def whole(value, what: str) -> int:
    try:
        number = int(str(value))
    except ValueError:
        raise InputError(f'{what} is "{value}". The gate needs a plain number here.') from None
    if not 0 <= number <= 10_000_000:
        raise InputError(f"{what} is {number}, which is out of range.")
    return number


def signal_name(value) -> str:
    name = str(value).strip().upper()
    return name if name.startswith("SIG") else "SIG" + name


def one(value) -> dict:
    """A block that may be written once: hcl2 gives a list of blocks, or a dict for `env = {}`."""
    if isinstance(value, list):
        merged = {}
        for item in value:
            if isinstance(item, dict):
                merged |= item
        return merged
    return value if isinstance(value, dict) else {}


def blocks(body: dict, what: str) -> list[dict]:
    found = body.get(what, [])
    if not isinstance(found, list) or not all(isinstance(item, dict) for item in found):
        raise InputError(f"{what} must be a block: {what} {{ ... }}.")
    return found


def _unquote(text: str) -> str:
    return text[1:-1] if len(text) >= 2 and text[0] == text[-1] == '"' else text


def _clean(node, variables: dict, missing: set):
    if isinstance(node, list):
        return [_clean(item, variables, missing) for item in node]
    if isinstance(node, dict):
        return {_unquote(str(key)): _clean(value, variables, missing)
                for key, value in node.items() if not str(key).startswith("__")}
    if not isinstance(node, str):
        return node

    def fill(match):
        name = match.group(1)
        if name in variables and not isinstance(variables[name], (list, dict)):
            return str(variables[name])
        missing.add(name)
        return match.group(0)

    text = _unquote(node)
    alone = re.fullmatch(r"\$\{\s*var\.(\w+)\s*\}|var\.(\w+)", text)
    if alone and (alone.group(1) or alone.group(2)) in variables:
        return variables[alone.group(1) or alone.group(2)]
    return re.sub(r"\$\{\s*var\.(\w+)\s*\}", fill, text)


def _labelled(items, what: str, repeat: bool = False):
    """Named blocks by name, or as pairs where Nomad allows the same name twice."""
    found, pairs = {}, []
    for block in items if isinstance(items, list) else []:
        for name, body in block.items() if isinstance(block, dict) else []:
            if not isinstance(body, dict):
                raise InputError(f'A {what} block needs a name, for example {what} "solver" {{ ... }}.')
            pairs.append((name, body))
            if name in found and not repeat:
                raise InputError(f'There are two {what} blocks named "{name}".')
            found[name] = body
    return pairs if repeat else found


def parse(text: str, which: str) -> Spec:
    if len(text) > MAX_CHARS:
        raise InputError(f"The {which} jobspec is longer than {MAX_CHARS:,} characters.")
    try:
        raw = hcl2.loads(text if text.endswith("\n") else text + "\n")
    except RecursionError:
        raise InputError(f"The {which} jobspec is nested too deeply.") from None
    except Exception as error:  # noqa: BLE001 (hcl2 passes on several lark exception types)
        line = getattr(error, "line", None)
        where = f" near line {line}" if isinstance(line, int) and line > 0 else ""
        raise InputError(f"The {which} jobspec is not valid HCL{where}.") from None
    missing: set[str] = set()
    variables = {}
    for name, body in _labelled(_clean(raw.get("variable", []), {}, set()), "variable").items():
        if "default" in body:
            variables[name] = body["default"]
    jobs = _labelled(_clean(raw.get("job", []), variables, missing), "job")
    if len(jobs) != 1:
        raise InputError(f"The {which} jobspec must hold one job block. It holds {len(jobs)}.")
    name, body = next(iter(jobs.items()))
    if not isinstance(body.get("datacenters", []), list):
        raise InputError(f"datacenters in the {which} jobspec must be a list of names.")
    if body.get("type", "service") not in ("service", "batch"):
        raise InputError(f'The {which} job has type "{body["type"]}". The gate covers service and batch jobs.')
    groups = {}
    for group_name, group in _labelled(body.get("group", []), "group").items():
        tasks = {n: Task(n, b) for n, b in _labelled(group.get("task", []), "task").items()}
        if not tasks:
            raise InputError(f'Group "{group_name}" in the {which} jobspec has no task.')
        update = one(body.get("update")) | one(group.get("update"))
        if body.get("type") == "batch" and update:
            raise InputError(f"The {which} job is a batch job with an update block. Nomad refuses that.")
        constraints = [rule for part in (body, group, *(t.body for t in tasks.values()))
                       for rule in blocks(part, "constraint")]
        groups[group_name] = Group(group_name, group, tasks, update, constraints)
    if not groups:
        raise InputError(f"The {which} jobspec has no group block.")
    spec = Spec(name, body, groups)
    for group in groups.values():  # read every number now, so a bad one is reported with its name
        _ = group.count, group.ask, group.main.kill_timeout
        whole(group.update.get("max_parallel", 1), "max_parallel")
        whole(group.update.get("canary", 0), "canary")
        for key in ("min_healthy_time", "healthy_deadline"):
            seconds(group.update.get(key, "10s"), key)
    if missing:
        spec.notes.append(f"No default for {', '.join('var.' + m for m in sorted(missing))} in the {which} jobspec, "
                          "so the gate compares the text of the expression.")
    return spec


def _show(value) -> str:
    if value is None:
        return "not set"
    if isinstance(value, list) and all(not isinstance(v, (dict, list)) for v in value):
        return ", ".join(map(str, value)) or "empty"
    if isinstance(value, (dict, list)):
        text = re.sub(r"(\$\{[^}]*\})|[{}\[\]']", lambda m: m.group(1) or "", str(value))
        return text if len(text) <= 160 else text[:157] + "..."
    return str(value)


def _same(before, after) -> bool:
    if isinstance(before, (dict, list)) or isinstance(after, (dict, list)):
        return before == after
    return str(before) == str(after)


def _compare(group, path, before: dict, after: dict, in_place: set, skip: set) -> list[Change]:
    changes = []
    for key in sorted((before.keys() | after.keys()) - skip):
        old, new = before.get(key), after.get(key)
        if key in MAPS:
            old, new = one(old), one(new)
            for inner in sorted(old.keys() | new.keys()):
                if not _same(old.get(inner), new.get(inner)):
                    changes.append(Change(group, f"{path}{key}.{inner}", _show(old.get(inner)),
                                          _show(new.get(inner)), "replace"))
        elif not _same(old, new):
            effect = "in-place" if key in in_place else "replace"
            known = key in in_place or key in MEASURED_REPLACE
            changes.append(Change(group, path + key, _show(old), _show(new), effect, known))
    return changes


def compare(before: Spec, after: Spec) -> list[Change]:
    """Every change, with what it does to a running allocation. An unknown field counts as a replace."""
    if before.name != after.name or any(not _same(before.body.get(k), after.body.get(k)) for k in SAME_JOB):
        return [Change(None, "job", before.name, after.name, "other-job")]
    changes = _compare(None, "", before.body, after.body, JOB_IN_PLACE, {"group", "variable"})
    for name in sorted(before.groups.keys() | after.groups.keys()):
        old, new = before.groups.get(name), after.groups.get(name)
        if new is None:
            changes.append(Change(name, "group", name, "removed", "stop"))
        elif old is None:
            changes.append(Change(name, "group", "not there", name, "add"))
        else:
            changes += _compare(name, "", old.body, new.body, GROUP_IN_PLACE, {"task", "count"})
            if old.count != new.count:
                changes.append(Change(name, "count", str(old.count), str(new.count),
                                      "stop" if new.count < old.count else "add"))
            for task in sorted(old.tasks.keys() | new.tasks.keys()):
                if task not in old.tasks or task not in new.tasks:
                    changes.append(Change(name, f"task {task}", "there" if task in old.tasks else "not there",
                                          "there" if task in new.tasks else "removed", "replace"))
                    continue
                a, b = old.tasks[task], new.tasks[task]
                changes += _compare(name, "", a.body, b.body, TASK_IN_PLACE, {"resources"})
                changes += _compare(name, "resources.", a.resources, b.resources, set(), set())
    return changes


def set_in_block(text: str, header: str, key: str | None, line: str) -> str:
    """Put `line` in the block that starts with `header`, in place of an existing `key = ...` line there."""
    start = re.search(rf"^[ \t]*{re.escape(header)}[ \t]*\{{", text, re.MULTILINE)
    if not start:
        raise InputError(f"Could not find `{header}` in the jobspec to edit it.")
    indent = re.match(r"[ \t]*", start.group(0)).group(0) + "  "
    depth, at = 1, start.end()
    # Strings, comments and heredocs may hold braces that do not count.
    token = re.compile(r'"(?:\\.|[^"\\\n])*"|#[^\n]*|//[^\n]*|/\*.*?\*/|<<-?(\w+)\n.*?\n[ \t]*\1(?=\n)|[{}]|\n', re.DOTALL)
    line_start = None
    while depth:
        found = token.search(text, at)
        if not found:
            raise InputError(f"The block `{header}` is not closed.")
        if found.group(0) == "{":
            depth += 1
        elif found.group(0) == "}":
            depth -= 1
        at = found.end()
        if found.group(0) == "\n" and depth == 1 and key and re.match(rf"[ \t]*{key}[ \t]*=", text[at:]):
            line_start = at
            break
    body = "\n".join(indent + part if part else part for part in line.split("\n"))
    if line_start is not None:
        end = text.find("\n", line_start)
        return text[:line_start] + body + text[end if end >= 0 else len(text):]
    rest = text[start.end():]
    return text[:start.end()] + "\n" + body + ("" if rest.startswith("\n") else "\n") + rest
