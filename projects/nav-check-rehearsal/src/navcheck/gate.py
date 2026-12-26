"""Decides whether the check may be switched on, from the replay and from what the client has answered."""
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from .config import CLASS_PATH, Config, tidy
from .replay import MONTH, History

FIXED_PATHS = ("when_input_missing", "distributions", "unchanged_nav_days", "tolerance_bps.default")


class Answer(BaseModel):
    value: float | str
    answer: Literal["agreed", "declined"]


@dataclass
class Gate:
    verdict: str
    lines: list[dict]
    questions: list[dict]
    gaps: list[dict]


def get(c: Config, path: str):
    if path.startswith(CLASS_PATH):
        return c.tolerance_for(path.removeprefix(CLASS_PATH))
    return c.tolerance_bps.default if path == "tolerance_bps.default" else getattr(c, path)


def departures(c: Config, baseline: Config) -> dict:
    """Every setting that is not what the client's text says, with its value now."""
    classes = sorted({*c.tolerance_bps.by_asset_class, *baseline.tolerance_bps.by_asset_class})
    return {p: get(c, p) for p in (*FIXED_PATHS, *(CLASS_PATH + n for n in classes)) if get(c, p) != get(baseline, p)}


def words(path: str, value) -> str:
    """One setting as a sentence for the client."""
    if path == "when_input_missing":
        return "Report a fund as not tested when its NAV or benchmark is missing" if value == "not_tested" else \
            "Let a fund pass when its NAV or benchmark is missing"
    if path == "distributions":
        return "Add distributions back on the ex-date" if value == "add_back" else "Compare NAVs without distributions"
    if path == "unchanged_nav_days":
        return f"Raise an exception when the NAV repeats for {value} business day{'s' if value != 1 else ''} in a row" \
            if value else "Do not look at repeated NAVs"
    group = path.removeprefix(CLASS_PATH) if path.startswith(CLASS_PATH) else "all other funds"
    return f"Use a tolerance of {tidy(value)} bps for {group}"


def _plural(n: int, one: str) -> str:
    return f"{n} {one}{'' if n == 1 else 's'}"


def _effect(without: dict, now: dict) -> str:
    parts = []
    for key, name in (("missed", "missed error"), ("false_alarms", "false alarm"), ("passed_untested", "untested pass")):
        d = without[key] - now[key]
        if d:
            other = {"missed error": "missed errors", "false alarm": "false alarms",
                     "untested pass": "untested passes"}[name]
            parts.append(f"{abs(d)} {'more' if d > 0 else 'fewer'} {name if abs(d) == 1 else other}")
    return "Without it: " + ", ".join(parts) + "." if parts else "Without it the counts on this history stay the same."


def _same(a, b) -> bool:
    return str(a) == str(b) if isinstance(a, str) or isinstance(b, str) else abs(a - b) < 1e-9


def undo(c: Config, baseline: Config, path: str) -> Config:
    if path.startswith(CLASS_PATH):
        return c.with_value(path, baseline.tolerance_bps.by_asset_class.get(path.removeprefix(CLASS_PATH)))
    return c.with_value(path, get(baseline, path))


def judge(h: History, c: Config, baseline: Config, answers: dict[str, Answer], budget: int) -> Gate:
    now = h.replay(c)
    n = now.counts
    questions, open_, refused, accepted = [], 0, 0, set()
    changed = departures(c, baseline)
    for path, value in changed.items():
        a = answers.get(path)
        status = a.answer if a and _same(a.value, value) else "ask"
        open_ += status == "ask"
        refused += status == "declined"
        questions.append({
            "path": path, "value": value, "status": status, "text": words(path, value), "asked": words(path, get(baseline, path)),
            "effect": _effect(h.replay(undo(c, baseline, path)).counts, n)})
    for path, a in answers.items():
        if a.answer != "declined" or path in changed:
            continue
        try:
            trial = h.replay(c.with_value(path, int(a.value) if path == "unchanged_nav_days" else a.value))
        except (ValueError, TypeError):
            continue
        closed = [t for r, t in zip(now.rows, trial.rows)
                  if (r["outcome"] == "missed" and t["outcome"] != "missed")
                  or (r["outcome"] == "passed untested" and t["outcome"] == "not tested")]
        accepted |= {(t["fund"], t["nav_date"]) for t in closed}
        questions.append({"path": path, "value": a.value, "status": "left out", "text": words(path, a.value),
                          "asked": words(path, get(c, path)), "effect": _gap_text(closed)})

    gaps = [r for r in now.rows if (r["fund"], r["nav_date"]) in accepted]
    missed = sum(r["outcome"] == "missed" and (r["fund"], r["nav_date"]) not in accepted for r in now.rows)
    untested = sum(r["result"] == "pass" and r["reason"] == "input missing"
                   and (r["fund"], r["nav_date"]) not in accepted for r in now.rows)
    lines = [
        _line(n["errors"] > 0, f"The error log holds {_plural(n['errors'], 'known error')} to test against"
              if n["errors"] else "There is no known error in the log, so this replay cannot show that the check catches one"),
        _line(missed == 0, f"{_plural(missed, 'known error')} missed" if missed else
              "No known error is missed" + (" outside the gaps the client accepted" if gaps else "")),
        _line(untested == 0, f"{_plural(untested, 'fund-day')} passed without a test" if untested else
              "No fund passes without a test" + (" outside the gaps the client accepted" if gaps else "")),
        _line(n["false_alarms"] * MONTH / n["days"] <= budget,
              f"{n['false_alarms_a_month']} false alarms a month, the limit is {budget}"),
        _line(open_ + refused == 0, f"{_plural(open_, 'change')} the client has not agreed to" if open_ else
              f"{_plural(refused, 'setting')} the client declined, still in the check" if refused else
              "Every setting is in the client's text or agreed"),
    ]
    ok = all(x["ok"] for x in lines)
    return Gate(("ready with known gaps" if gaps else "ready") if ok else "not ready", lines, questions, gaps)


def _line(ok: bool, text: str) -> dict:
    return {"ok": ok, "text": text}


def _gap_text(closed: list[dict]) -> str:
    if not closed:
        return "Leaving it out loses nothing on this history."
    first = closed[0]
    more = f" and {_plural(len(closed) - 1, 'other fund-day')}" if len(closed) > 1 else ""
    return f"The client accepts this gap: {first['fund']} on {first['nav_date']}{more}."
