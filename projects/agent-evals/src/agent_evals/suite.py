"""The bundled task suite: 30 questions, each with a gold tool path and a checker.

Gold steps are written with ``{n}`` (observation n) and ``{n#}`` (first number in
observation n) placeholders and executed once at import, so every gold step carries
resolved arguments and its true observation. A checker decides success from the
final answer only; trajectory quality is judged separately against the gold path.
"""

import re
from dataclasses import dataclass

from agent_evals.tools import exec_tool

_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def first_number(text: str) -> float | None:
    m = _NUM.search(text)
    return float(m.group()) if m else None


def fill(args: dict, observations: list[str]) -> dict:
    out: dict = {}
    for key, value in args.items():
        if isinstance(value, str):
            for i, obs in enumerate(observations):
                num = first_number(obs)
                value = value.replace(f"{{{i}#}}", "" if num is None else _fmt(num))
                value = value.replace(f"{{{i}}}", obs)
        out[key] = value
    for key, value in out.items():
        if key == "value" and isinstance(value, str):
            out[key] = float(value)
    return out


def _fmt(num: float) -> str:
    return str(int(num)) if num == int(num) else repr(num)


@dataclass(frozen=True)
class GoldStep:
    tool: str
    args: dict
    observation: str


@dataclass(frozen=True)
class Task:
    id: str
    category: str
    question: str
    gold: tuple[GoldStep, ...]
    check_kind: str
    expected: str | float
    tol: float = 0.0

    @property
    def final(self) -> str:
        return self.gold[-1].observation


def check(task: Task, answer: str) -> bool:
    if not answer:
        return False
    if task.check_kind == "num":
        got = first_number(answer)
        return got is not None and abs(got - float(task.expected)) <= task.tol
    return str(task.expected).lower() in answer.lower()


def _calc(expr: str) -> tuple[str, dict]:
    return "calculator", {"expression": expr}


def _conv(value, src: str, dst: str) -> tuple[str, dict]:
    return "convert", {"value": value, "from_unit": src, "to_unit": dst}


def _days(a: str, b: str) -> tuple[str, dict]:
    return "date_diff", {"start": a, "end": b}


def _find(q: str) -> tuple[str, dict]:
    return "search", {"query": q}


_SPECS: list[tuple[str, str, str, list, str, object, float]] = [
    ("t01", "arithmetic", "What is 17 * 23?", [_calc("17*23")], "num", 391, 0),
    ("t02", "arithmetic", "Compute (125 + 75) / 8", [_calc("(125+75)/8")], "num", 25, 0),
    ("t03", "arithmetic", "What is 2^10?", [_calc("2^10")], "num", 1024, 0),
    ("t04", "arithmetic", "Evaluate 144 / 12 - 5", [_calc("144/12-5")], "num", 7, 0),
    ("t05", "arithmetic", "What is 3.5 * 4 + 1.25?", [_calc("3.5*4+1.25")], "num",
     15.25, 0),
    ("t06", "percent", "What is 15% of 240?", [_calc("15/100*240")], "num", 36, 0),
    ("t07", "percent", "What is 7.5% of 800?", [_calc("7.5/100*800")], "num", 60, 0),
    ("t08", "units", "Convert 5 km to miles", [_conv(5, "km", "mi")], "num", 3.1069,
     0.001),
    ("t09", "units", "Convert 100 fahrenheit to celsius",
     [_conv(100, "fahrenheit", "celsius")], "num", 37.7778, 0.001),
    ("t10", "units", "How many ounces are in 2 pounds?", [_conv(2, "lb", "oz")], "num",
     32, 0.01),
    ("t11", "units", "Convert 12 inches to centimeters",
     [_conv(12, "inches", "centimeters")], "num", 30.48, 0.001),
    ("t12", "units", "Convert 0 celsius to kelvin", [_conv(0, "celsius", "kelvin")],
     "num", 273.15, 0.001),
    ("t13", "dates", "How many days between 2024-01-01 and 2024-03-01?",
     [_days("2024-01-01", "2024-03-01")], "num", 60, 0),
    ("t14", "dates", "How many days between 2023-12-25 and 2024-01-05?",
     [_days("2023-12-25", "2024-01-05")], "num", 11, 0),
    ("t15", "lookup", "How tall is Tower Arden?", [_find("Tower Arden height")], "num",
     324, 0),
    ("t16", "lookup", "How long is Brindle Bridge?", [_find("Brindle Bridge length")],
     "num", 1.2, 0.001),
    ("t17", "lookup", "When was Quillon Labs founded?", [_find("Quillon Labs founded")],
     "contains", "2019-03-14", 0),
    ("t18", "lookup", "What is the standard shipping fee per parcel?",
     [_find("standard shipping fee")], "num", 12, 0),
    ("t19", "lookup", "What is the capital of Atlantis?", [_find("capital Atlantis")],
     "contains", "no matching", 0),
    ("t20", "chained", "How many feet tall is Tower Arden?",
     [_find("Tower Arden height"), _conv("{0#}", "m", "ft")], "num", 1062.9921, 0.01),
    ("t21", "chained", "How many miles long is Brindle Bridge?",
     [_find("Brindle Bridge length"), _conv("{0#}", "km", "mi")], "num", 0.7456, 0.001),
    ("t22", "chained", "What is 20% of the days between 2024-01-01 and 2024-04-10?",
     [_days("2024-01-01", "2024-04-10"), _calc("20/100*{0}")], "num", 20, 0),
    ("t23", "chained", "How many days between the founding of Quillon Labs and the "
     "launch of the Halden project?",
     [_find("Quillon Labs founded"), _find("Halden project launched"),
      _days("2019-03-14", "2021-09-01")], "num", 902, 0),
    ("t24", "chained", "What would 12 parcels cost in shipping at the standard fee?",
     [_find("standard shipping fee"), _calc("{0#}*12")], "num", 144, 0),
    ("t25", "chained", "How much do 8 standard parcels weigh in pounds?",
     [_find("standard parcel weighs"), _calc("8*{0#}"), _conv("{1}", "kg", "lb")],
     "num", 44.0925, 0.01),
    ("t26", "chained", "How high is Mount Kelso, in feet?",
     [_find("Mount Kelso height"), _conv("{0#}", "m", "ft")], "num", 9350.3937, 0.01),
    ("t27", "chained", "What is 40% of the height of Mount Kelso in meters?",
     [_find("Mount Kelso height"), _calc("40/100*{0#}")], "num", 1140, 0),
    ("t28", "chained", "Convert 72 fahrenheit to celsius and then to kelvin",
     [_conv(72, "f", "c"), _conv("{0#}", "c", "k")], "num", 295.3722, 0.001),
    ("t29", "chained", "What is 15% of 240, plus 8?", [_calc("0.15*240+8")], "num", 44,
     0),
    ("t30", "chained", "How many days between 2024-02-28 and 2024-03-01, times 3?",
     [_days("2024-02-28", "2024-03-01"), _calc("{0}*3")], "num", 6, 0),
]


def _build() -> tuple[Task, ...]:
    tasks = []
    for tid, cat, question, steps, kind, expected, tol in _SPECS:
        observations: list[str] = []
        gold = []
        for tool, args in steps:
            resolved = fill(args, observations)
            obs, ok = exec_tool(tool, resolved)
            assert ok, (tid, tool, resolved, obs)
            observations.append(obs)
            gold.append(GoldStep(tool, resolved, obs))
        tasks.append(Task(tid, cat, question, tuple(gold), kind, expected, tol))
    return tuple(tasks)


TASKS = _build()
BY_ID = {t.id: t for t in TASKS}
