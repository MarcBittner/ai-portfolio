"""The eight entry rules. Code decides; a note only supplies facts with the words that state them.

Two things hold everywhere: a missing line is never a no, and a date that cannot be placed on one side
of a limit goes to a nurse.
"""
from dataclasses import dataclass
from datetime import date, timedelta

from .reader import key
from .when import month_span, months_before, resolve

SCREENING_DAY = date(2027, 1, 4)
DEFAULTS = {"age_min": 40, "age_max": 75, "hba1c_min": 7.0, "hba1c_max": 10.5, "hba1c_days": 90,
            "ldl_min": 70, "ldl_days": 365, "egfr_min": 45, "egfr_days": 180, "bmi_min": 25, "bmi_days": 365,
            "glp1_months": 6, "mi_months": 12}
LABS = {
    "hba1c": ("HbA1c", "%", {"%": lambda v: v, "mmol/mol": lambda v: 0.09148 * v + 2.152}),
    "ldl": ("LDL cholesterol", "mg/dL", {"mg/dL": lambda v: v, "mmol/L": lambda v: v * 38.67}),
    "egfr": ("eGFR", "mL/min/1.73m2", {"mL/min/1.73m2": lambda v: v}),
    "bmi": ("BMI", "kg/m2", {"kg/m2": lambda v: v}),
}
# A "never", "none" or "stopped" line says nothing about the time after it, so an old one is not enough.
NO_IS_GOOD_FOR = timedelta(days=365)


def day(d: date) -> str:
    return f"{d.day} {d.strftime('%b %Y')}"


def span(low: date, high: date) -> str:
    return day(low) if low == high else f"{day(low)} to {day(high)}"


def number(v: float) -> str:
    return f"{round(v, 1):g}"


def result(status: str, why: str, lines=(), kind: str = "") -> dict:
    return {"status": status, "why": why, "lines": sorted(set(lines)), "kind": kind}


@dataclass
class Evidence:
    sort: str  # "event" (happened or in use), "no" (never or none), "vague" (cannot be placed)
    written: date
    line: int
    when: tuple[date, date] | None = None


def parse_when(value: str | None) -> tuple[date, date] | None:
    if not value:
        return None
    parts = [int(p) for p in value.split("-")]
    if len(parts) == 1:
        return date(parts[0], 1, 1), date(parts[0], 12, 31)
    if len(parts) == 2:
        return month_span(*parts)
    return date(*parts), date(*parts)


def note_facts(line: dict, readings: dict) -> list[dict]:
    return readings.get(key(line["date"], line["text"]), []) if line["kind"] == "Note" else []


def timeline(found: list[Evidence], months: int, what: str, happened: str) -> dict:
    """Shared by the medicine rule and the heart attack rule: did it happen inside the last N months?"""
    cutoff = months_before(SCREENING_DAY, months)
    recent = SCREENING_DAY - NO_IS_GOOD_FOR
    events = [e for e in found if e.sort == "event"]
    inside = [e for e in events if e.when and e.when[0] >= cutoff]
    across = [e for e in events if e.when and e.when[0] < cutoff <= e.when[1]]
    noes = [e for e in found if e.sort == "no"]
    vague = [e for e in found if e.sort == "vague"] + [e for e in events if not e.when]
    since = f"since {day(cutoff)} ({months} months before screening)"
    if inside:
        last = max(inside, key=lambda e: e.written)
        later = [e for e in noes if e.written >= last.written]
        if later:
            return result("ask", f"The lines disagree: one says {what} {happened} {since}, a later one says no.",
                          [last.line, *(e.line for e in later)], "conflict")
        return result("not_met", f"{what} {happened} {span(*last.when)}, which is {since}.", [last.line])
    if across:
        e = across[0]
        return result("ask", f"The line means some time from {span(*e.when)}. The limit, {day(cutoff)}, "
                      "falls inside that range.", [e.line], "unclear")
    if vague:
        return result("ask", f"A line mentions it but does not settle whether {what} {happened} {since}.",
                      [e.line for e in vague], "unclear")
    good = noes + events
    if not good:
        return result("ask", f"No line says either way about {what}. Silence is not a no.", kind="silence")
    latest = max(good, key=lambda e: e.written)
    if latest.written < recent:
        return result("ask", f"The newest line about {what} is from {day(latest.written)}, more than a year ago.",
                      [latest.line], "old")
    if latest.sort == "no":
        return result("met", f"A line of {day(latest.written)} says no.", [latest.line])
    return result("met", f"It was {span(*latest.when)}, before {day(cutoff)}.", [latest.line])


def glp1_evidence(lines: list[dict], readings: dict) -> list[Evidence]:
    found = []
    for line in lines:
        written = date.fromisoformat(line["date"])
        if line["kind"] == "MedicationStatement" and line["drug"] != "metformin":
            if line["status"] == "never":
                found.append(Evidence("no", written, line["n"]))
            elif line["status"] == "taking":
                found.append(Evidence("event", written, line["n"], (written, written)))
            else:
                found.append(Evidence("event", written, line["n"], parse_when(line.get("ended"))))
        for fact in note_facts(line, readings):
            if fact["topic"] != "glp1":
                continue
            if fact["says"] == "never":
                found.append(Evidence("no", written, line["n"]))
            elif fact["says"] == "takes":
                found.append(Evidence("event", written, line["n"], (written, written)))
            elif fact["says"] == "stopped":
                when = resolve(fact.get("when"), written)
                found.append(Evidence("event", written, line["n"], when))
            else:
                found.append(Evidence("vague", written, line["n"]))
    return found


def mi_evidence(lines: list[dict], readings: dict) -> list[Evidence]:
    found = []
    for line in lines:
        written = date.fromisoformat(line["date"])
        if line["kind"] == "Condition" and line["code"] == "mi":
            if line.get("refuted"):
                found.append(Evidence("no", written, line["n"]))
            else:
                found.append(Evidence("event", written, line["n"], parse_when(line.get("onset"))))
        for fact in note_facts(line, readings):
            if fact["topic"] != "heart_attack":
                continue
            if fact["says"] == "none":
                found.append(Evidence("no", written, line["n"]))
            elif fact["says"] == "had":
                found.append(Evidence("event", written, line["n"], resolve(fact.get("when"), written)))
            else:
                found.append(Evidence("vague", written, line["n"]))
    return found


def diabetes(lines: list[dict], readings: dict) -> dict:
    said: dict[str, list[tuple[date, int]]] = {}
    for line in lines:
        codes = [line["code"]] if line["kind"] == "Condition" else []
        codes += [{"type2": "t2d", "type1": "t1d"}.get(f["says"], f["says"])
                  for f in note_facts(line, readings) if f["topic"] == "diabetes"]
        for code in codes:
            if code in ("t2d", "t1d", "prediabetes", "unsure"):
                said.setdefault(code, []).append((date.fromisoformat(line["date"]), line["n"]))
    numbers = {code: [n for _, n in rows] for code, rows in said.items()}
    if "t2d" in said and "t1d" in said:
        return result("ask", "One line says type 1 and another type 2.", numbers["t1d"] + numbers["t2d"], "conflict")
    if "t2d" in said:
        return result("met", f"Type 2 diabetes is on the record, {day(max(said['t2d'])[0])}.", numbers["t2d"])
    if "t1d" in said:
        return result("not_met", "The record says type 1 diabetes, not type 2.", numbers["t1d"])
    if "unsure" in said:
        return result("ask", "Diabetes or high sugar is mentioned, but not which type.", numbers["unsure"], "unclear")
    if "prediabetes" in said:
        if max(said["prediabetes"])[0] >= SCREENING_DAY - NO_IS_GOOD_FOR:
            return result("not_met", "The record says prediabetes, not diabetes.", numbers["prediabetes"])
        return result("ask", "An old line says prediabetes. Nothing newer says.", numbers["prediabetes"], "old")
    return result("ask", "No line says either way about diabetes. Silence is not a no.", kind="silence")


def lab(code: str, lines: list[dict], readings: dict, low: float, high: float | None, days: int) -> dict:
    name, unit, convert = LABS[code]
    oldest = SCREENING_DAY - timedelta(days=days)
    values = [x for x in lines if x["kind"] == "Observation" and x["code"] == code]
    latest = max(values, key=lambda x: (x["date"], x["n"]), default=None)
    notes = [(x, f) for x in lines for f in note_facts(x, readings)
             if f["topic"] == "lab" and f["says"] == code and (not latest or x["date"] > latest["date"])]
    want = f"{number(low)} to {number(high)} {unit}" if high is not None else f"{number(low)} {unit} or higher"

    def inside(v: float) -> bool:
        return v >= low and (high is None or v <= high)

    if not latest or date.fromisoformat(latest["date"]) < oldest:
        if latest:
            why = (f"The newest {name} value is from {day(date.fromisoformat(latest['date']))}. "
                   f"The rule needs one from {day(oldest)} or later.")
        else:
            why = f"No {name} value on the record. The rule needs one from {day(oldest)} or later."
        if notes:
            why += " A note mentions one, and a number told in a note does not count as a result."
        cited = ([latest["n"]] if latest else []) + [x["n"] for x, _ in notes]
        return result("ask", why, cited, "old" if latest else "silence")
    if latest["unit"] not in convert:
        return result("ask", f"The value is in a unit this rule does not know: {latest['unit']}.", [latest["n"]],
                      "unclear")
    value = convert[latest["unit"]](latest["value"])
    shown = f"{number(value)} {unit}" if latest["unit"] == unit else (
        f"{latest['value']:g} {latest['unit']}, which is {number(value)} {unit},")
    when = day(date.fromisoformat(latest["date"]))
    for line, fact in notes:
        told = fact.get("value")
        if told is not None:
            # A told number has no unit: these ranges tell the two units apart.
            if code == "hba1c" and told > 20:
                told = convert["mmol/mol"](told)
            elif code == "ldl" and told < 15:
                told = convert["mmol/L"](told)
        if told is not None and inside(told) != inside(value):
            return result("ask", f"{name} was {shown} on {when}, but a newer note tells of {fact['value']:g}, "
                          "which would change the answer.", [latest["n"], line["n"]], "conflict")
    if inside(value):
        return result("met", f"{name} {shown} on {when}. Wanted: {want}.", [latest["n"]])
    return result("not_met", f"{name} {shown} on {when}. Wanted: {want}.", [latest["n"]])


def age(born: str, low: int, high: int) -> dict:
    b = date.fromisoformat(born)
    years = SCREENING_DAY.year - b.year - ((SCREENING_DAY.month, SCREENING_DAY.day) < (b.month, b.day))
    return result("met" if low <= years <= high else "not_met",
                  f"Born {day(b)}, so {years} on screening day. Wanted: {low} to {high}.")


def answer_line(answer: dict, n: int) -> dict:
    """A nurse's answer is one more dated line on the record, judged like any other."""
    rule, choice, today = answer["rule"], answer["choice"], SCREENING_DAY.isoformat()
    line = {"n": n, "date": today, "nurse": True}
    if rule in LABS:
        return {**line, "kind": "Observation", "code": rule, "value": answer["value"], "unit": answer["unit"]}
    if rule == "diabetes":
        return {**line, "kind": "Condition", "code": choice}
    if rule == "glp1":
        status = {"never": "never", "takes": "taking", "stopped": "stopped"}[choice]
        return {**line, "kind": "MedicationStatement", "drug": "glp1", "status": status, "ended": answer.get("date")}
    if choice == "none":
        return {**line, "kind": "Condition", "code": "mi", "refuted": True}
    return {**line, "kind": "Condition", "code": "mi", "onset": answer.get("date")}


def decide(record: dict, readings: dict, answers, params: dict) -> dict:
    p = params
    lines = list(record["lines"])
    for answer in answers:
        if answer["patient"] == record["id"]:
            lines.append(answer_line(answer, len(lines) + 1))
    answered = {a["rule"] for a in answers if a["patient"] == record["id"]}

    def about(rule: str) -> list[dict]:
        """Once a nurse has answered a rule, the answer settles it."""
        if rule not in answered:
            return lines
        added = lines[len(record["lines"]):]
        mine = [a["rule"] for a in answers if a["patient"] == record["id"]]
        return [line for line, r in zip(added, mine) if r == rule]

    out = {
        "age": age(record["born"], p["age_min"], p["age_max"]),
        "diabetes": diabetes(about("diabetes"), readings),
        "hba1c": lab("hba1c", about("hba1c"), readings, p["hba1c_min"], p["hba1c_max"], p["hba1c_days"]),
        "ldl": lab("ldl", about("ldl"), readings, p["ldl_min"], None, p["ldl_days"]),
        "egfr": lab("egfr", about("egfr"), readings, p["egfr_min"], None, p["egfr_days"]),
        "bmi": lab("bmi", about("bmi"), readings, p["bmi_min"], None, p["bmi_days"]),
        "glp1": timeline(glp1_evidence(about("glp1"), readings), p["glp1_months"], "a GLP-1 medicine", "was used"),
        "mi": timeline(mi_evidence(about("mi"), readings), p["mi_months"], "a heart attack", "happened"),
    }
    statuses = {r["status"] for r in out.values()}
    verdict = "not_fit" if "not_met" in statuses else "nurse" if "ask" in statuses else "fits"
    return {"id": record["id"], "verdict": verdict, "rules": [{"id": k, **v} for k, v in out.items()],
            "added": lines[len(record["lines"]):]}
