"""Reads the four files a visitor can edit and says in plain words what is wrong with them."""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import yaml

NAMES = {"release": "release.yaml", "cases": "cases.yaml", "results": "results.csv", "issues": "issues.csv"}
KNOWN = "ship as known issue"
MAX_CHARS = 200_000
RESULT_HEAD = ["Case", "Config", "Build", "Status"]
ISSUE_HEAD = ["Key", "Summary", "Case", "Config", "Severity", "Fixed by", "Workaround", "Crashes per 1000", "Decision"]
STATUS = {"passed": "passed", "pass": "passed", "failed": "failed", "fail": "failed"}


class FileError(ValueError):
    pass


class Loader(yaml.SafeLoader):
    """Numbers remember how they were written, so that version 26.10 does not turn into 26.1."""


def _written(kind, construct):
    typed = type("Written", (kind,), {"__str__": lambda self: self.text})

    def read(loader, node):
        n = typed(construct(loader, node))
        n.text = node.value
        return n
    return read


Loader.add_constructor("tag:yaml.org,2002:int", _written(int, yaml.SafeLoader.construct_yaml_int))
Loader.add_constructor("tag:yaml.org,2002:float", _written(float, yaml.SafeLoader.construct_yaml_float))


def version(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    area: str
    minutes: int
    covers: tuple
    on: tuple
    every_build: bool
    safety: bool
    automated: bool
    from_version: str


@dataclass(frozen=True)
class Release:
    name: str
    now: datetime
    go: datetime
    work: tuple
    fly: tuple
    build_minutes: int
    crash_limit: float
    builds: dict
    changes: dict
    modules: dict
    configs: dict
    people: dict
    units: dict
    can_borrow: dict
    borrowed: tuple
    held_back: tuple
    stepped: tuple
    ready: datetime
    cases: dict
    results: tuple
    issues: tuple
    invented: bool
    ways: dict = field(default_factory=dict)      # what each test reaches, worked out once

    @property
    def candidate(self):
        return next(iter(self.builds))


def moment(value, where):
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        raise FileError(f"{where} must be a date and time such as 2027-03-15 08:00, not {str(value)[:40]!r}.") from None


def _hours(value, where):
    m = re.fullmatch(r"(\d{1,2}):(\d\d)\s*-\s*(\d{1,2}):(\d\d)", str(value).strip())
    if m:
        a, b = int(m[1]) * 60 + int(m[2]), int(m[3]) * 60 + int(m[4])
        if a < b <= 1440:
            return a, b
    raise FileError(f"{where} must be hours of one day such as 08:00-18:00, not {str(value)[:40]!r}.")


def _number(value, where, low, high, whole=True):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high or (whole and value != int(value)):
        raise FileError(f"{where} must be a {'whole ' if whole else ''}number from {low} to {high}, not {str(value)[:40]!r}.")
    return int(value) if whole else float(value)


def _map(value, where):
    if not isinstance(value, dict):
        raise FileError(f"{where} must be a list of names with a colon after each one.")
    return {str(k): v for k, v in value.items()}


def _names(value, where, known, what):
    if value is None:
        return ()
    if not isinstance(value, list):
        raise FileError(f"{where} must be a list in square brackets.")
    out = tuple(dict.fromkeys(str(v) for v in value))
    for v in out:
        if v not in known:
            raise FileError(f"{where} names {v[:40]!r}, but there is no such {what}.")
    return out


def read_yaml(text, name):
    if len(text) > MAX_CHARS:
        raise FileError(f"{name} is longer than {MAX_CHARS:,} characters.")
    # Deep nesting costs the parser seconds, and neither file needs it.
    depth = 0
    for ch in re.findall(r"[\[\]{}]", text):
        depth = max(0, depth + (1 if ch in "[{" else -1))
        if depth > 20:
            raise FileError(f"{name} has brackets inside brackets more than 20 deep.")
    try:
        if any(isinstance(t, yaml.AliasToken) for t in yaml.scan(text)):
            raise FileError(f"{name} uses a YAML alias (*name). Write the value out.")
        node = yaml.compose(text, Loader=yaml.SafeLoader)
        _no_doubles(node, name)
        data = Loader("").construct_document(node) if node else None
    except (yaml.YAMLError, RecursionError, ValueError) as e:
        if isinstance(e, FileError):
            raise
        mark = getattr(e, "problem_mark", None)
        raise FileError(f"{name} cannot be read" + (f" at line {mark.line + 1}: {e.problem}." if mark else ".")) from None
    return _map(data, name)


def _no_doubles(node, name):
    if isinstance(node, yaml.MappingNode):
        seen = set()
        for k, v in node.value:
            if k.value in seen if isinstance(k, yaml.ScalarNode) else False:
                raise FileError(f"{name} line {k.start_mark.line + 1} names {k.value[:40]!r} a second time.")
            if isinstance(k, yaml.ScalarNode):
                seen.add(k.value)
            _no_doubles(v, name)
    elif isinstance(node, yaml.SequenceNode):
        for v in node.value:
            _no_doubles(v, name)


def read_csv(text, head, name):
    if len(text) > MAX_CHARS:
        raise FileError(f"{name} is longer than {MAX_CHARS:,} characters.")
    try:
        rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    except csv.Error as e:
        raise FileError(f"{name} is not a readable CSV file: {e}.") from None
    if not rows:
        raise FileError(f"{name} is empty. Its first line must be: {','.join(head)}")
    found = [h.strip().lower() for h in rows[0]]
    missing = [h for h in head if h.lower() not in found]
    if missing:
        raise FileError(f"{name} has no column {missing[0]!r}. Its first line must have: {','.join(head)}")
    at = {h: found.index(h.lower()) for h in head}
    out = []
    for i, row in enumerate(rows[1:], 2):
        if not any(c.strip() for c in row):
            continue
        out.append((i, {h: row[c].strip() if c < len(row) else "" for h, c in at.items()}))
    return out


def _cases(text, configs, modules):
    out = {}
    raw = read_yaml(text, "cases.yaml")
    if not 1 <= len(raw) <= 80:
        raise FileError("cases.yaml must have 1 to 80 tests.")
    for id_, c in raw.items():
        where = f"cases.yaml, test {id_[:40]!r}"
        c = _map(c, where)
        extra = set(c) - {"title", "area", "minutes", "covers", "runs_on", "every_build", "safety", "automated", "from"}
        if extra:
            raise FileError(f"{where} has a field this page does not know: {min(extra)[:40]!r}.")
        if c.get("area") not in ("update", "flight", "app"):
            raise FileError(f"{where}: area must be update, flight or app.")
        for flag in ("every_build", "safety", "automated"):
            if not isinstance(c.get(flag, False), bool):
                raise FileError(f"{where}: {flag} must be true or false.")
        if c["area"] == "flight" and c.get("automated"):
            raise FileError(f"{where}: a flight needs a pilot, so it cannot be automated.")
        covers = _names(c.get("covers"), f"{where}: covers", modules, "module in release.yaml")
        if not covers:
            raise FileError(f"{where} covers no module, so nobody can tell when a pass is out of date.")
        on = _names(c.get("runs_on"), f"{where}: runs_on", configs, "config in release.yaml") or tuple(configs)
        out[id_] = Case(id_, str(c.get("title", id_))[:120], c["area"], _number(c.get("minutes"), f"{where}: minutes", 1, 600), covers, on,
                        c.get("every_build", False), c.get("safety", False), c.get("automated", False), str(c.get("from", "")))
    return out


def _results(text, cases, configs, builds):
    out = []
    for line, r in read_csv(text, RESULT_HEAD, "results.csv"):
        for col, known in (("Case", cases), ("Config", configs), ("Build", builds)):
            if r[col] not in known:
                raise FileError(f"results.csv line {line}: {col} {r[col][:40]!r} is not in the other files.")
        status = STATUS.get(r["Status"].lower())
        if not status:
            raise FileError(f"results.csv line {line}: Status must be passed or failed, not {r['Status'][:40]!r}.")
        out.append((r["Case"], r["Config"], r["Build"], status))
    return tuple(out)


def _issues(text, cases, configs, changes):
    out, seen = [], set()
    for line, r in read_csv(text, ISSUE_HEAD, "issues.csv"):
        where = f"issues.csv line {line}"
        if not r["Key"] or r["Key"] in seen:
            raise FileError(f"{where}: Key must be there and be used once.")
        seen.add(r["Key"])
        if r["Severity"].lower() not in ("safety", "major", "minor"):
            raise FileError(f"{where}: Severity must be safety, major or minor.")
        for col, known in (("Case", cases), ("Config", configs)):
            if r[col] not in known:
                raise FileError(f"{where}: {col} {r[col][:40]!r} is not in the other files.")
        if r["Config"] not in cases[r["Case"]].on:
            raise FileError(f"{where}: test {r['Case']!r} does not run on {r['Config']!r}.")
        if r["Fixed by"] and r["Fixed by"] not in changes:
            raise FileError(f"{where}: Fixed by {r['Fixed by'][:40]!r} is not a change in release.yaml.")
        try:
            crashes = float(r["Crashes per 1000"] or 0)
        except ValueError:
            crashes = -1
        if not 0 <= crashes <= 1000:
            raise FileError(f"{where}: Crashes per 1000 must be a number from 0 to 1000.")
        if r["Decision"].lower() not in ("", KNOWN):
            raise FileError(f"{where}: Decision must be empty or '{KNOWN}'.")
        out.append({"key": r["Key"][:40], "summary": r["Summary"][:200], "case": r["Case"], "config": r["Config"], "severity": r["Severity"].lower(),
                    "fixed_by": r["Fixed by"], "workaround": r["Workaround"][:200], "crashes": crashes, "known": bool(r["Decision"])})
    if len(out) > 100:
        raise FileError("issues.csv has more than 100 open issues.")
    return tuple(out)


def load(files):
    raw = read_yaml(files["release"], "release.yaml")
    needed = ("release", "now", "go_no_go", "work_hours", "fly_hours", "builds", "changes", "modules", "configs", "people", "units")
    for key in needed:
        if raw.get(key) is None:
            raise FileError(f"release.yaml has no {key!r}.")
    now, go = moment(raw["now"], "now"), moment(raw["go_no_go"], "go_no_go")
    if go <= now:
        raise FileError("go_no_go must be later than now.")
    if go - now > timedelta(days=10):
        raise FileError("This page plans up to 10 days. Move now closer to go_no_go.")

    changes = {}
    modules = {}
    configs = {}
    for k, v in _map(raw["configs"], "configs").items():
        v = _map(v, f"config {k[:40]!r}")
        if not v.get("controller") or not v.get("vehicle"):
            raise FileError(f"Config {k[:40]!r} needs a controller and a vehicle.")
        configs[k] = {f: str(v.get(f, "")) for f in ("controller", "os", "vehicle")}
    if not 1 <= len(configs) <= 12:
        raise FileError("release.yaml must have 1 to 12 configs.")
    controllers = {c["controller"] for c in configs.values()}
    mods = _map(raw["modules"], "modules")
    for k, v in mods.items():
        v = _map(v or {}, f"module {k[:40]!r}")
        modules[k] = {"uses": _names(v.get("uses"), f"Module {k!r}: uses", mods, "module"),
                      "only": _names(v.get("only"), f"Module {k!r}: only", controllers, "controller")}
    if len(modules) > 200:
        raise FileError("release.yaml has more than 200 modules.")
    for k, v in _map(raw["changes"], "changes").items():
        v = _map(v, f"change {k[:40]!r}")
        touches = _names(v.get("touches"), f"Change {k!r}: touches", modules, "module")
        if not touches:
            raise FileError(f"Change {k!r} must say which modules it touches.")
        changes[k] = {"title": str(v.get("title", k))[:120], "touches": touches}
    if len(changes) > 60:
        raise FileError("release.yaml has more than 60 changes.")
    builds = {k: frozenset(_names(v, f"Build {k!r}", changes, "change")) for k, v in _map(raw["builds"], "builds").items()}
    if not 1 <= len(builds) <= 40:
        raise FileError("release.yaml must have 1 to 40 builds.")

    people = {k: str(v) for k, v in _map(raw["people"], "people").items()}
    if not 1 <= len(people) <= 12:
        raise FileError("release.yaml must have 1 to 12 people.")
    for k, v in people.items():
        if v not in ("pilot", "bench"):
            raise FileError(f"{k[:40]!r} must be a pilot or bench.")
    units = {k: _number(v, f"units: {k[:40]!r}", 0, 20) for k, v in _map(raw["units"], "units").items()}
    borrow = {}
    for k, v in _map(raw.get("can_borrow") or {}, "can_borrow").items():
        v = _map(v, f"can_borrow {k[:40]!r}")
        borrow[k] = {"from": str(v.get("from", "another team"))[:60], "ready": moment(v.get("ready"), f"can_borrow {k!r}: ready")}
    fly = _hours(raw["fly_hours"], "fly_hours")
    cases = _cases(files["cases"], configs, modules)
    build_minutes = _number(raw.get("build_minutes", 0), "build_minutes", 0, 2880)
    ready = moment(raw["candidate_ready"], "candidate_ready") if raw.get("candidate_ready") else now
    return Release(
        name=str(raw["release"])[:30], now=now, go=go, work=_hours(raw["work_hours"], "work_hours"), fly=fly, build_minutes=build_minutes,
        crash_limit=_number(raw.get("crash_limit", 5), "crash_limit", 0, 1000, whole=False), builds=builds, changes=changes, modules=modules,
        configs=configs, people=people, units=units, can_borrow=borrow, borrowed=_names(raw.get("borrowed"), "borrowed", borrow, "unit under can_borrow"),
        held_back=_names(raw.get("held_back"), "held_back", controllers, "controller"), stepped=_stepped(raw.get("stepped_updates"), configs, cases),
        invented=bool(raw.get("invented_results")),
        ready=max(ready, now), cases=cases, results=_results(files["results"], cases, configs, builds), issues=_issues(files["issues"], cases, configs, changes))


def not_a_step(configs, cases, controller, old, via):
    """Why this controller cannot go from the old version through the other one. Empty when it can."""
    if version(via) <= version(old):
        return f"{via} is not newer than {old}"
    on = {v: {k for c in cases.values() if c.from_version == v for k in c.on if configs[k]["controller"] == controller} for v in (old, via)}
    gap = [k for k in configs if k in on[old] - on[via]]
    if gap or not on[via]:
        return f"no update test from {via} runs on {gap[0] if gap else controller}"
    return ""


def _stepped(value, configs, cases):
    """Each entry reads 'C2 26.2 through 26.4'."""
    controllers = {c["controller"] for c in configs.values()}
    versions = {c.from_version for c in cases.values() if c.from_version}
    out = []
    for v in value or []:
        m = re.fullmatch(r"(.+) (\S+) through (\S+)", str(v))
        if not m or m[1] not in controllers or m[2] not in versions or m[3] not in versions or m[2] == m[3]:
            raise FileError(f"stepped_updates: {str(v)[:60]!r} must read like 'C2 26.2 through 26.4', with versions the update tests start from.")
        if no := not_a_step(configs, cases, m[1], m[2], m[3]):
            raise FileError(f"stepped_updates: {str(v)[:60]!r} is not possible, because {no}.")
        out.append((m[1], m[2], m[3]))
    return tuple(out)


def set_key(text, key, value):
    """Replaces one top-level key and leaves every other line, comments included, as it was."""
    line = f"{key}: {value}"
    lines = text.rstrip("\n").split("\n")
    node = yaml.compose(text, Loader=yaml.SafeLoader)
    keys = [k for k, _ in node.value]
    for i, k in enumerate(keys):
        if k.value == key:
            a = k.start_mark.line
            b = keys[i + 1].start_mark.line if i + 1 < len(keys) else len(lines)
            while b > a + 1 and (not lines[b - 1].strip() or lines[b - 1].lstrip().startswith("#")):
                b -= 1
            return "\n".join(lines[:a] + [line] + lines[b:]) + "\n"
    return "\n".join([*lines, line]) + "\n"


def _item(name):
    """A change name as YAML reads it back. Quoted unless it is plainly a word such as ch-231."""
    return name if re.fullmatch(r"[A-Za-z]+-[\w-]+", name) else flow([name])[1:-1]


def flow(items):
    # Quoted, so that a name with a colon or a version such as 26.2 stays text.
    return "[" + ", ".join('"' + i.replace("\\", "\\\\").replace('"', '\\"') + '"' for i in items) + "]"


def add_build(text, name, changes):
    lines = text.split("\n")
    at = next((i for i, x in enumerate(lines) if re.fullmatch(r"builds:\s*(#.*)?", x)), None)
    if at is None:
        raise FileError("Write the builds in release.yaml one per line, so this page can add the next one.")
    first = next((x for x in lines[at + 1:] if x.strip() and not x.lstrip().startswith("#")), "  ")
    pad = first[:len(first) - len(first.lstrip())] or "  "
    return "\n".join([*lines[:at + 1], f"{pad}{name}: [{', '.join(_item(c) for c in changes)}]", *lines[at + 1:]])


def add_results(text, rows):
    """Puts new rows under the header's own column order."""
    head = [h.strip().lower() for h in next(csv.reader(io.StringIO(text.lstrip("\ufeff"))))]
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    for row in rows:
        named = dict(zip([h.lower() for h in RESULT_HEAD], row, strict=True))
        w.writerow([named.get(h, "") for h in head])
    return text.rstrip("\n") + "\n" + out.getvalue()


def decide(text, key):
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    head = [h.strip().lower() for h in rows[0]]
    k, d = head.index("key"), head.index("decision")
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    for i, row in enumerate(rows):
        if i and len(row) > k and row[k].strip() == key:
            row = row + [""] * (d + 1 - len(row))
            row[d] = KNOWN
        w.writerow(row)
    return out.getvalue()
