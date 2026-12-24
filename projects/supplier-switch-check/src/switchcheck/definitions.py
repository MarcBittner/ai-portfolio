import calendar
import copy
import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

import yaml

from .values import NoNumber

DIRECTORY = Path(__file__).resolve().parents[2] / "defs"
MEASURES = {"average_income", "average_spending", "months_with_income", "income_to_spending", "days_below_zero",
            "overdraft_fees", "days_of_history"}
CODES = {"no_records", "not_enough_history", "no_balance"}
MONTH_KINDS = {"full_calendar_months", "trailing_months"}


class BadDefinition(ValueError):
    pass


@dataclass(frozen=True)
class Window:
    start: int
    end: int
    buckets: tuple[tuple[int, int], ...]
    needs: int

    def holds(self, day: int) -> bool:
        return self.start <= day <= self.end


def digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def add_months(day: date, n: int) -> date:
    index = day.year * 12 + day.month - 1 + n
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


class Definition:
    def __init__(self, data: dict):
        self.data = data
        try:
            self.version = str(data["version"])
            self.attributes: dict[str, dict] = data["attributes"]
            if set(data["codes"]) != CODES:
                raise BadDefinition(f"codes must be exactly {sorted(CODES)}")
            for name, a in self.attributes.items():
                if a["measure"] not in MEASURES:
                    raise BadDefinition(f"{name}: unknown measure {a['measure']}")
                if a["measure"] != "days_of_history" and a["window"] not in data["windows"]:
                    raise BadDefinition(f"{name}: unknown window {a['window']}")
            for name, w in data["windows"].items():
                length = w["months"] if w["kind"] in MONTH_KINDS else w["days"] if w["kind"] == "days" else 0
                if not (isinstance(length, int) and length > 0 and isinstance(w["min_history_days"], int)):
                    raise BadDefinition(f"window {name}: needs a known kind, a length and min_history_days")
            self.wording = {k: tuple(w.upper() for w in data["wording"][k]) for k in ("own_transfer", "refund", "overdraft_fee")}
        except (KeyError, TypeError) as e:
            raise BadDefinition(f"definition file is missing or misuses {e}") from e
        self.hash = digest(data)

    def window(self, name: str, fetched: date) -> Window:
        w = self.data["windows"][name]
        if w["kind"] == "days":
            starts = [fetched - timedelta(days=w["days"]), fetched]
        else:
            anchor = fetched.replace(day=1) if w["kind"] == "full_calendar_months" else fetched
            starts = [add_months(anchor, -i) for i in range(w["months"], -1, -1)]
        days = [d.toordinal() for d in starts]
        return Window(days[0], days[-1] - 1, tuple((a, b - 1) for a, b in pairwise(days)),
                      w["min_history_days"])

    def label(self, name: str) -> str:
        a = self.attributes[name]
        return a["label"].format(**self.data["windows"].get(a.get("window"), {}))

    def no_number(self, code: str, **facts) -> NoNumber:
        c = self.data["codes"][code]
        return NoNumber(code, c["sent_as"], c["text"].format(**facts))


def read(path: Path) -> Definition:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise BadDefinition("a definition file holds one mapping")
    return Definition(data)


_known: dict[str, Definition] = {}


def remember(name: str, definition: Definition) -> None:
    _known[name] = definition


def choose(choice: dict) -> Definition:
    """A definition by name, with the edit a visitor made to its main window."""
    base = choice["base"]
    if base not in _known:
        path = DIRECTORY / f"{base}.yaml"
        if not path.is_file():
            raise BadDefinition(f"no definition called {base}")
        _known[base] = read(path)
    edit = choice["edit"]
    if not edit:
        return _known[base]
    data = copy.deepcopy(_known[base].data)
    if all(data["windows"]["main"][k] == v for k, v in edit.items()):
        return _known[base]
    data["windows"]["main"].update(edit)
    data["version"] = f"{base}-edited"
    return Definition(data)


# What can differ between two versions, each as (cause, function that carries it over).
def _kind(target: dict, source: dict) -> None:
    for name, w in source["windows"].items():
        mine = target["windows"].get(name)
        if mine and (mine["kind"] in MONTH_KINDS) != (w["kind"] in MONTH_KINDS):
            # Months and days have no length in common, so the length comes along with the kind.
            target["windows"][name] = {**w, "min_history_days": mine["min_history_days"]}
        elif mine:
            mine["kind"] = w["kind"]


def _history(target: dict, source: dict) -> None:
    for name, w in source["windows"].items():
        if name in target["windows"]:
            target["windows"][name]["min_history_days"] = w["min_history_days"]


def _length(target: dict, source: dict) -> None:
    for name, w in source["windows"].items():
        for field in ("months", "days"):
            if field in w and field in target["windows"].get(name, {}):
                target["windows"][name][field] = w[field]


def _rest(target: dict, source: dict) -> None:
    windows = target["windows"]
    target.update({k: copy.deepcopy(v) for k, v in source.items() if k not in ("windows", "version", "note")})
    target["windows"] = {name: windows.get(name, copy.deepcopy(w)) for name, w in source["windows"].items()}


PARTS = {"window_kind": _kind, "window_length": _length, "history_needed": _history,
         "other_definition": _rest}


def blend(left: Definition, right: Definition, parts) -> Definition:
    """The left definition with these parts taken from the right one."""
    data = copy.deepcopy(left.data)
    for name, apply in PARTS.items():
        if name in parts:
            apply(data, right.data)
    return Definition(data)
