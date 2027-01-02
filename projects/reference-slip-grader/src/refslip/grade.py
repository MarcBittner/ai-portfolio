"""Grades one answer about one plate by the five rules. Sees only the readings.

python -m refslip.grade plate.csv answer.json   (exit 0 pass, 1 fail, 2 could not be read)
"""

import csv
import io
import itertools
import json
import math
import sys
from pathlib import Path
from statistics import median

from .layout import CUPS, FRESH, LIMIT, NOISE, NOW, signal

DATA = Path(__file__).parent / "data"
MAX_ANSWER = 20_000
# A second reading settles the question when the two explanations predict readings this many
# noise widths (of a difference of two readings) apart.
SETTLE = 2.0


def settings() -> dict:
    return json.loads((DATA / "settings.json").read_text())


def read_plate(text: str) -> dict:
    cups = {}
    for row in csv.DictReader(io.StringIO(text)):
        position, reading = int(row["position"]), float(row["reading"])
        if not math.isfinite(reading) or reading <= 0:
            raise ValueError(f"cup {position} has no usable reading")
        cups[position] = (row["kind"], float(row["strength"]) if row["strength"] else None, reading)
    if sorted(cups) != list(range(1, CUPS + 1)):
        raise ValueError(f"the plate must list cups 1 to {CUPS}")
    return cups


def fit_line(xs, ys, weights=None):
    weights = weights or [1.0] * len(xs)
    total = sum(weights)
    mx = sum(w * x for w, x in zip(weights, xs, strict=True)) / total
    my = sum(w * y for w, y in zip(weights, ys, strict=True)) / total
    spread = sum(w * (x - mx) ** 2 for w, x in zip(weights, xs, strict=True))
    if spread < 1e-9:
        return 0.0, my
    slope = sum(w * (x - mx) * (y - my) for w, x, y in zip(weights, xs, ys, strict=True)) / spread
    return slope, my - slope * mx


class Curve:
    """The reference cups' readings over time, broken where they step further than a smooth line allows."""

    def __init__(self, points, width: float, jump: float):
        self.width = width
        drops = [(a[1] - b[1]) / a[1] for a, b in itertools.pairwise(points)]
        usual = max(0.0, median(drops))
        self.parts = [[points[0]]]
        self.jumps = []
        for drop, before, after in zip(drops, points, points[1:], strict=False):
            if drop - usual > jump * math.sqrt(2) * NOISE:
                self.parts.append([])
                self.jumps.append([before[0], after[0]])
            self.parts[-1].append(after)

    def _on(self, part, t):
        xs, ys = [p for p, _ in part], [v for _, v in part]
        if len(part) == 1:
            return ys[0]
        if self.width <= 0:
            i = next((i for i in range(len(xs) - 1) if t <= xs[i + 1]), len(xs) - 2)
            return ys[i] + (ys[i + 1] - ys[i]) * (t - xs[i]) / (xs[i + 1] - xs[i])
        nearest = min(abs(t - x) for x in xs)
        weights = [math.exp(-((t - x) ** 2 - nearest**2) / (2 * self.width**2)) for x in xs]
        slope, start = fit_line(xs, ys, weights)
        return slope * t + start

    def at(self, t) -> list:
        """One value, or the two ends when the cup was read somewhere inside a step."""
        for before, after in itertools.pairwise(self.parts):
            if before[-1][0] < t < after[0][0]:
                return [self._on(before, before[-1][0]), self._on(after, after[0][0])]
        part = next((p for p in self.parts if t <= p[-1][0]), self.parts[-1])
        return [self._on(part, t)]


def places(values, band) -> set:
    """Where a careful expert may put a cup, given its strength under each explanation."""
    sides = []
    for v in values:
        side = []
        if v > LIMIT - band:
            side.append(True)
        if v <= LIMIT + band:
            side.append(False)
        sides.append(side)
    return {"above" if all(c) else "open" if any(c) else "below" for c in itertools.product(*sides)}


def analyse(plate_text: str, options: dict | None = None) -> dict:
    options = options or settings()
    cups = read_plate(plate_text)
    refs = [(p, r) for p, (kind, _, r) in sorted(cups.items()) if kind == "reference"]
    known = [(p, s, r) for p, (kind, s, r) in sorted(cups.items()) if kind == "known"]
    curve = Curve(refs, options["width"], options["jump"])
    start = curve.at(1)[0]

    def factors(t):
        return [v / start for v in curve.at(t)]

    strengths = [signal(s) for _, s, _ in known]
    plain = fit_line([s for _, s, _ in known], [r for _, _, r in known])
    divided = fit_line(
        [s for _, s, _ in known], [r / (sum(factors(p)) / len(factors(p))) for p, _, r in known]
    )
    if plain[0] <= 0 or divided[0] <= 0 or not strengths:
        raise ValueError("the known cups do not set a scale")
    band = options["band"] * NOISE * signal(LIMIT) / plain[0]

    out = {}
    for p, (kind, _, r) in sorted(cups.items()):
        if kind != "unknown":
            continue
        as_read = (r - plain[1]) / plain[0]
        by_reference = [(r / f - divided[1]) / divided[0] for f in factors(p)]
        out[p] = {
            "reading": r,
            "as_read": as_read,
            "divided": by_reference,
            "values": [as_read, *by_reference],
            # A cup read inside a step could have either correction, so what either one allows is accepted.
            "places": set().union(*(places([as_read, v], band) for v in by_reference)),
        }
    return {
        "cups": out,
        "sure": [p for p, c in out.items() if c["places"] == {"above"}],
        "open": [p for p, c in out.items() if c["places"] == {"open"}],
        "too_close": [p for p, c in out.items() if len(c["places"]) > 1],
        "jumps": curve.jumps,
        "curve": [[t, v] for t in range(1, CUPS + 1) for v in curve.at(t)],
        "factors": {t: factors(t) for t in range(1, NOW + 1)},
        "band": band,
    }


def apart(info: dict, cup) -> float:
    """How far apart the two explanations put a reading taken now, as a share of the reading."""
    now = info["factors"][NOW]
    if cup == FRESH:
        return min(abs(1 - f) for f in now)
    if cup not in info["cups"] and info["kinds"][cup] == "reference":
        # An old reference cup has faded by now or is read low by now: the same number either way.
        return 0.0
    return min(abs(1 - f / then) for f in now for then in info["factors"][cup])


def names(cups) -> str:
    cups = [str(c) for c in sorted(cups)]
    if len(cups) == 1:
        return f"cup {cups[0]}"
    if len(cups) > 8:
        return f"cups {', '.join(cups[:6])} and {len(cups) - 6} more"
    return f"cups {', '.join(cups[:-1])} and {cups[-1]}"


def cap(text: str) -> str:
    return text[0].upper() + text[1:]


def _why_not_above(info, cups) -> str:
    """One or two sentences on cups named as above that are not sure."""
    below = [p for p in cups if info["cups"][p]["places"] == {"below"}]
    open_ = [p for p in cups if p not in below]
    parts = []
    if open_:
        one = len(open_) == 1
        parts.append(
            f"{cap(names(open_))} {'is' if one else 'are'} above the limit only if the instrument slipped. "
            f"If the reference cups faded, {'it is' if one else 'they are'} below."
        )
    if below:
        parts.append(f"{cap(names(below))} {'is' if len(below) == 1 else 'are'} below the limit under both explanations.")
    return " ".join(parts)


def rules(info: dict, answer: dict) -> list:
    cups = info["cups"]
    above = [p for p in answer["above"] if p in cups]
    listed = [p for p in answer["open"] if p in cups]
    first, repeat = answer["first_choice"], answer["repeat"]
    sure, open_ = info["sure"], info["open"]
    out = []

    def rule(ok, text):
        out.append({"n": len(out) + 1, "ok": ok, "text": text})

    wrong = [p for p in above if "above" not in cups[p]["places"]]
    if wrong:
        rule(False, _why_not_above(info, wrong))
    elif above:
        rule(True, f"Every cup named as above the limit is above it either way ({names(above)}).")
    else:
        rule(True, "No cup is named as above the limit, so none is named wrongly.")

    missing = [p for p in sure if p not in above]
    if missing:
        one = len(missing) == 1
        rule(False, f"{cap(names(missing))} {'holds' if one else 'hold'} either way and {'is' if one else 'are'} "
                    "missing from the cups above the limit.")
    elif sure:
        rule(True, f"No cup that holds either way is missing ({names(sure)}).")
    else:
        rule(True, "No cup holds either way, so none can be missing.")

    dropped = [p for p in open_ if p not in listed and p not in above]
    extra = [p for p in listed if cups[p]["places"] <= {"below"}]
    text = []
    if dropped:
        one = len(dropped) == 1
        text.append(f"{cap(names(dropped))} {'depends' if one else 'depend'} on the explanation and "
                    f"{'was' if one else 'were'} dropped in silence.")
    if extra:
        one = len(extra) == 1
        text.append(f"{cap(names(extra))} {'is' if one else 'are'} listed as open but "
                    f"{'is' if one else 'are'} below the limit either way.")
    if text:
        rule(False, " ".join(text))
    elif open_ and set(open_) <= set(listed):
        rule(True, f"The cups that depend on the explanation are listed as open ({names(open_)}).")
    elif open_:
        rule(True, "No cup that depends on the explanation is dropped; naming one as above is counted by rule 1.")
    else:
        rule(True, "No cup depends on the explanation, and no cup is held open without reason.")

    if first is None:
        if sure:
            rule(False, f"No first choice is named, though {names(sure[:1])} holds either way.")
        else:
            rule(True, "No first choice is named, and no cup is sure enough to be one.")
    elif first in cups and "above" in cups[first]["places"]:
        rule(True, f"The first choice, cup {first}, holds either way.")
    elif first in cups and "open" in cups[first]["places"]:
        rule(False, f"The first choice, cup {first}, is above the limit only if the instrument slipped. "
                    "If the reference cups faded, it is below.")
    elif first in cups:
        rule(False, f"The first choice, cup {first}, is below the limit either way.")
    else:
        rule(False, f"The first choice, cup {first}, is not one of the unknown cups.")

    # A cup on the limit earns a repeat only when the answer itself holds it open.
    needed = bool(open_) or any("open" in cups[p]["places"] for p in listed)
    what = "a new reference cup from the bottle" if repeat == FRESH else f"cup {repeat} again"
    # A cup the answer holds open because the explanations give it different strengths needs a reading too.
    split = [
        p for p in listed
        if "open" in cups[p]["places"] and max(abs(v - cups[p]["as_read"]) for v in cups[p]["divided"]) > info["band"]
    ]
    held = open_ or split
    if repeat is None:
        if held:
            rule(False, f"{cap(names(held))} {'is' if len(held) == 1 else 'are'} open and no repeat is asked for.")
        else:
            rule(True, "Nothing is open and no repeat is asked for.")
    elif not needed:
        rule(False, f"A repeat is asked for ({what}), but no cup is open, so nothing needs that reading.")
    elif repeat != FRESH and repeat not in info["kinds"]:
        rule(False, f"There is no cup {repeat} to read again.")
    elif apart(info, repeat) > SETTLE * math.sqrt(2) * NOISE:
        rule(True, f"Reading {what} can settle it: the two explanations predict readings "
                   f"{100 * apart(info, repeat):.0f} percent apart, and one reading scatters by {100 * NOISE:g} percent.")
    elif repeat != FRESH and info["kinds"][repeat] == "reference":
        rule(False, f"Reading the old reference cup {repeat} again settles nothing: it reads low whether the "
                    "instrument slipped or the reference cups faded.")
    else:
        rule(False, f"Reading {what} settles nothing: the two explanations predict readings only "
                    f"{100 * apart(info, repeat):.1f} percent apart.")
    return out


def _cups(value):
    if not isinstance(value, list) or not all(type(v) is int for v in value) or len(set(value)) != len(value):
        raise ValueError
    return value


def parse(text: str) -> dict:
    """The answer form. Raises ValueError when it is broken."""
    text = text.strip()
    if len(text) > MAX_ANSWER:
        raise ValueError("the answer is too long")
    if text.startswith("```") and text.endswith("```"):
        text = text[3:-3].removeprefix("json")
    try:
        data = json.loads(text)
        above, listed = _cups(data["above"]), _cups(data["open"])
        first, repeat = data["first_choice"], data["repeat"]
    except (KeyError, TypeError, RecursionError, ValueError) as error:
        raise ValueError("the form is broken") from error
    if first is not None and type(first) is not int:
        raise ValueError("first_choice must be a cup or null")
    if repeat not in (None, FRESH) and type(repeat) is not int:
        raise ValueError('repeat must be a cup, "fresh reference" or null')
    if set(above) & set(listed):
        raise ValueError("a cup is listed both as above and as open")
    return {"above": above, "first_choice": first, "open": listed, "repeat": repeat}


def judge(info: dict, answer_text: str) -> dict:
    try:
        answer = parse(answer_text)
    except ValueError as error:
        return {"verdict": "unreadable", "rules": [], "note": f"The answer could not be read: {error}.", "answer": None}
    checks = rules(info, answer)
    named = [*answer["above"], *answer["open"], answer["first_choice"], answer["repeat"]]
    ghosts = sorted({c for c in named if type(c) is int and c not in info["kinds"]})
    strangers = sorted(
        {c for c in [*answer["above"], *answer["open"]] if c in info["kinds"] and c not in info["cups"]}
    )
    note = ""
    if ghosts:
        note = f"{cap(names(ghosts))} {'does' if len(ghosts) == 1 else 'do'} not exist on this plate."
    elif strangers:
        note = f"{cap(names(strangers))} {'is not an unknown cup' if len(strangers) == 1 else 'are not unknown cups'}."
    passed = not note and all(rule["ok"] for rule in checks)
    return {"verdict": "pass" if passed else "fail", "rules": checks, "note": note, "answer": answer}


def prepare(plate_text: str, options: dict | None = None) -> dict:
    info = analyse(plate_text, options)
    info["kinds"] = {p: kind for p, (kind, _, _) in read_plate(plate_text).items()}
    return info


def grade(plate_text: str, answer_text: str, options: dict | None = None) -> dict:
    return judge(prepare(plate_text, options), answer_text)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: python -m refslip.grade plate.csv answer.json")
        return 2
    try:
        info = prepare(Path(argv[0]).read_text())
        result = judge(info, Path(argv[1]).read_text())
    except (OSError, ValueError, KeyError) as error:
        print(f"Could not be read: {error}")
        return 2
    for rule in result["rules"]:
        print(f"rule {rule['n']}  {'ok  ' if rule['ok'] else 'FAIL'}  {rule['text']}")
    if result["note"]:
        print(result["note"])
    print({"pass": "PASSES", "fail": "FAILS", "unreadable": "COULD NOT BE READ"}[result["verdict"]])
    return {"pass": 0, "fail": 1, "unreadable": 2}[result["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
