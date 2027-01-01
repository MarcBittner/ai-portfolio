"""From one patient's FHIR records to occasions, and from occasions to what each reader sees."""

from dataclasses import dataclass, field

from . import fhir, rules
from .pairs import DISAGREE, SAME, TWO
from .records import Record

NURSE = "Nurse Ines Ferro"
# Above this, says the National Heart, Lung, and Blood Institute, a pressure needs medical attention.
# Warning when either number is above its limit is our own cautious choice.
VERY_HIGH = (180, 120)
MOST_LINES = 12
NAMES = {
    "practice": "Our visit",
    "outside": "Outside specialist",
    "home": "Home cuff",
    "lab": "Laboratory",
    "wristband": "Wristband",
}


@dataclass
class Occasion:
    """One blood pressure reading as the rules see it: one or more records, maybe older versions."""

    records: list[Record]
    older: list[Record] = field(default_factory=list)
    rules: list[str] = field(default_factory=list)
    held: bool = False

    @property
    def kept(self) -> Record | None:
        if self.held or not self.records:
            return None
        return min(self.records, key=lambda r: rules.SHOW_FIRST.index(r.source))

    @property
    def first(self) -> Record:
        return (self.records or self.older)[0]

    @property
    def very_high(self) -> bool:
        return any(v[0] > VERY_HIGH[0] or v[1] > VERY_HIGH[1] for v in map(rules.values, self.records))


def records_of(resources: list[dict]) -> list[Record]:
    emergency = {
        f"Encounter/{r['id']}" for r in resources if r["resourceType"] == "Encounter" and r["class"]["code"] == "EMER"
    }
    return [
        fhir.read_record(r, r.get("encounter", {}).get("reference") in emergency)
        for r in resources
        if r["resourceType"] == "Observation" and fhir.code_of(r) == fhir.PANEL
    ]


def occasions(records: list[Record]) -> list[Occasion]:
    live = sorted(rules.current(records), key=lambda r: (rules.moment(r), rules.SHOW_FIRST.index(r.source)))
    group = list(range(len(live)))

    def root(i: int) -> int:
        while group[i] != i:
            i = group[i]
        return i

    decisions = []
    for i, a in enumerate(live):
        for j in range(i + 1, len(live)):
            if abs((rules.day(live[j]) - rules.day(a)).days) > 1:
                continue
            decision = rules.decide(a, live[j])
            decisions.append((i, j, decision))
            if decision.answer in (SAME, DISAGREE):
                group[root(j)] = root(i)

    found: dict[int, Occasion] = {}
    for i, r in enumerate(live):
        found.setdefault(root(i), Occasion([])).records.append(r)
    for i, j, decision in decisions:
        if decision.answer in (SAME, DISAGREE):
            occasion = found[root(i)]
            occasion.held |= decision.answer == DISAGREE
            _add(occasion.rules, decision.rule)
        elif decision.answer == TWO and rules.day(live[i]) == rules.day(live[j]):
            for end in (i, j):
                _add(found[root(end)].rules, f"a second reading that day is separate: {decision.rule}")

    result = list(found.values())
    for old in sorted((r for r in records if r not in live), key=lambda r: r.version):
        same = lambda r, old=old: (r.source, r.number) == (old.source, old.number)
        home = next((o for o in result if any(map(same, o.records + o.older))), None)
        if home is None:
            home = next((o for o in result if o.records and rules.decide(o.records[0], old).answer != TWO), None)
        if home is None:
            home = Occasion([])
            result.append(home)
        home.older.append(old)
        newest = max((r for r in records if same(r)), key=lambda r: r.version)
        if newest.version > old.version:
            _add(home.rules, rules.decide(old, newest).rule)
    return sorted(result, key=lambda o: rules.moment(o.first), reverse=True)


def _add(texts: list[str], text: str) -> None:
    if text not in texts:
        texts.append(text)


def number(r: Record) -> str:
    return "{:.0f}/{:.0f}".format(*rules.values(r))


def short_day(r: Record) -> str:
    return f"{rules.day(r):%b} {rules.day(r).day}"


def long_day(r: Record) -> str:
    return f"{rules.day(r):%B} {rules.day(r).day}"


def when(r: Record) -> str:
    if len(r.taken) == 10:
        return short_day(r)
    local = rules.moment(r).astimezone(rules.LOCAL)
    return f"{short_day(r)}, {local.hour}:{local.minute:02d}"


def source_name(r: Record) -> str:
    return "Emergency visit" if r.setting == "emergency" else NAMES[r.source]


def _as_written(r: Record) -> str:
    unit = " kPa" if r.unit == "kPa" else ""
    values = f"{r.systolic:g}/{r.diastolic:g}{unit}"
    if len(r.taken) == 10:
        return f"{values}, day only"
    zone = "UTC" if r.taken.endswith("Z") else "local time"
    return f"{values} at {r.taken[11:16]} {zone}"


def _path(o: Occasion) -> list[str]:
    steps = [f"{source_name(r)} record, as written: {_as_written(r)}" for r in o.records]
    steps += [
        f"{source_name(r)} record, version {r.version} ({r.status.replace('-', ' ')}): {_as_written(r)}. Kept, not used"
        for r in o.older
    ]
    steps.append("Read as a FHIR Observation with two parts, upper and lower number")
    steps += [f"Rule: {text}" for text in o.rules or ["only one record of this reading"]]
    sources = sorted({r.source for r in o.records + o.older}, key=rules.SHOW_FIRST.index)
    steps.append("dbt: " + " and ".join(f"stg_{s}" for s in sources) + ", then readings, then bp_control")
    return steps


def bp_line(o: Occasion, choice: str | None) -> dict:
    r = o.first
    line = {
        "moment": rules.moment(r),
        "name": "Blood pressure",
        "time": when(r),
        "day": long_day(r),
        "source": " and ".join(dict.fromkeys(source_name(x) for x in (o.records or o.older))),
        "value": "",
        "unit": "mm Hg",
        "note": "",
        "held": o.held,
        "numbers": [],
        "counts": bool(o.records),
        "path": _path(o),
    }
    if o.held:
        line["note"] = (
            f"Held: cannot be told from the records. {NURSE} measures again"
            if choice == "unknown"
            else f"Held: two records disagree. {NURSE} is asked"
        )
        line["numbers"] = [f"{source_name(x)}: {number(x)}" for x in o.records]
    elif o.kept:
        line["value"] = number(o.kept)
        if len(o.records) > 1:
            line["note"] = "One reading, sent more than once: shown once"
        elif any(x.version < o.kept.version for x in o.older):
            line["note"] = "Corrected: the newer version is shown"
        if choice in ("practice", "outside") and any(x.status == "entered-in-error" for x in o.older):
            whose = "practice's" if choice == "practice" else "outside"
            line["note"] = f"{NURSE}: the {whose} record is right. The other is kept as entered in error"
    else:
        line["note"] = "Withdrawn as entered in error: no value"
    return line


def other_line(o: dict) -> dict:
    taken = Record(fhir.source_of(o), "", o["effectiveDateTime"], 0, 0)
    q = o["valueQuantity"]
    return {
        "moment": rules.moment(taken),
        "name": o["code"]["text"],
        "time": when(taken),
        "source": NAMES[taken.source],
        "value": f"{q['value']:g}",
        "unit": q["unit"],
        "note": "",
        "held": False,
        "numbers": [],
        "counts": True,
        "path": [
            f"{NAMES[taken.source]} record, received with its own unit: {q['value']:g} {q['unit']}",
            "Read as a FHIR Observation",
            "Nothing else says the same thing, so no rule was needed",
        ],
    }


def timeline(resources: list[dict], found: list[Occasion], choice: str | None) -> list[dict]:
    lines = [bp_line(o, choice) for o in found]
    lines += [
        other_line(r) for r in resources if r["resourceType"] == "Observation" and fhir.code_of(r) != fhir.PANEL
    ]
    lines.sort(key=lambda line: line["moment"], reverse=True)
    return [{k: v for k, v in line.items() if k != "moment"} for line in lines[:MOST_LINES]]


def headline(lines: list[dict]) -> str:
    total = sum(line["counts"] for line in lines)
    held = [line for line in lines if line["held"]]
    if not held:
        return f"{total} values, none held back."
    words = {1: "One", 2: "Two", 3: "Three"}
    numbers = " and ".join(n.split(": ")[1] for n in held[0]["numbers"])
    date = held[0]["day"]
    verb = "is" if len(held) == 1 else "are"
    return (
        f"{words.get(len(held), len(held))} of {total} values {verb} held back: "
        f"the two records of the {date} reading say {numbers}."
    )


def doctor_view(found: list[Occasion]) -> dict:
    """What the doctor sees. A held value is never silent."""
    readings = [o for o in found if o.records and o.first.setting != "emergency"]
    latest = "No blood pressure on record"
    alerts = []
    if readings:
        top = readings[0]
        if top.held:
            latest = f"Latest blood pressure, {short_day(top.first)}: in dispute"
        else:
            latest = f"Latest blood pressure, {short_day(top.first)}: {number(top.kept)} mm Hg"
            if top.very_high:
                alerts.append("This reading is very high (above 180/120).")
    for o in found:
        if o.held:
            text = f"A reading of {long_day(o.first)} is in dispute"
            if o.very_high:
                text += ", and one of the two records is very high. Measure today."
            else:
                text += "."
            alerts.append(text)
    return {"latest": latest, "alerts": alerts}
