"""Invented reactor protection design: one scram parameter, four channels, two trip systems."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CHANNELS = ("A1", "A2", "B1", "B2")
LIMIT_MS = 100
FILTER_LIMIT_MS = 10


class Design(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cards: dict[str, str] = {c: f"Card {c}" for c in CHANNELS}
    power: dict[str, str] = {c: f"Supply {c}" for c in CHANNELS}
    trip_unit: Literal["analog", "fpga"] = "analog"
    filter_ms: int = Field(0, ge=0, le=200)
    reset: Literal["manual", "auto"] = "manual"
    power_loss: Literal["trip", "hold"] = "trip"
    bypass: Literal["keyswitch", "software"] = "keyswitch"
    display_link: Literal["one-way", "two-way"] = "one-way"

    @field_validator("cards", "power")
    @classmethod
    def every_channel(cls, value: dict[str, str]) -> dict[str, str]:
        if set(value) != set(CHANNELS):
            raise ValueError("give exactly channels A1, A2, B1 and B2")
        if any(not 0 < len(v) <= 40 for v in value.values()):
            raise ValueError("names must be 1 to 40 characters")
        return value


BASELINE = Design()


def _with(**changes) -> Design:
    return Design(**{**BASELINE.model_dump(), **changes})


PACKAGES = {
    "CP-101": {
        "title": "Replace analog trip units with FPGA trip cards",
        "drawing": "Looks like a card-for-card swap on the elementary drawing.",
        "design": _with(trip_unit="fpga", filter_ms=20, reset="auto"),
    },
    "CP-102": {
        "title": "Put two channels on each input card",
        "drawing": "Halves the card count in the cabinet drawing.",
        "design": _with(cards={"A1": "Card 1", "A2": "Card 1", "B1": "Card 2", "B2": "Card 2"}),
    },
    "CP-103": {
        "title": "Feed the cabinet from one supply per bay",
        "drawing": "Tidies the connection and route drawing.",
        "design": _with(power={"A1": "Bay 1 supply", "B1": "Bay 1 supply", "A2": "Bay 2 supply", "B2": "Bay 2 supply"}),
    },
    "CP-104": {
        "title": "Add a plant computer link for the operator display",
        "drawing": "One new network line to the display cabinet.",
        "design": _with(display_link="two-way", bypass="software"),
    },
    "CP-101R": {
        "title": "Revised FPGA trip card package",
        "drawing": "CP-101 with a 5 ms filter and the manual reset kept.",
        "design": _with(trip_unit="fpga", filter_ms=5),
    },
}


def scram(state: dict[str, bool]) -> bool:
    """One-out-of-two taken twice."""
    return (state["A1"] or state["A2"]) and (state["B1"] or state["B2"])


def components(design: Design) -> list[tuple[str, list[str], tuple[str, ...]]]:
    """Each failable part with the channels it serves and the ways it can fail."""
    parts = [(f"Pressure transmitter {c}", [c], ("stuck", "spurious")) for c in CHANNELS]
    for name in dict.fromkeys(design.cards[c] for c in CHANNELS):
        parts.append((name, [c for c in CHANNELS if design.cards[c] == name], ("stuck", "spurious")))
    for name in dict.fromkeys(design.power[c] for c in CHANNELS):
        parts.append((name, [c for c in CHANNELS if design.power[c] == name], ("lost",)))
    return parts


def single_failures(design: Design) -> list[dict]:
    rows = []
    for name, served, modes in components(design):
        for mode in modes:
            forced = {"stuck": False, "spurious": True, "lost": design.power_loss == "trip"}[mode]
            demand = {c: forced if c in served else True for c in CHANNELS}
            quiet = {c: forced if c in served else False for c in CHANNELS}
            if not scram(demand):
                result = "defeats scram"
            elif scram(quiet):
                result = "causes scram"
            else:
                result = "tolerated"
            rows.append({"component": name, "mode": mode, "channels": served, "result": result})
    return rows


def response_ms(design: Design) -> int:
    transmitter, logic, pilot = 30, 5, 40
    trip_unit = {"analog": 10, "fpga": 20}[design.trip_unit]
    return transmitter + trip_unit + design.filter_ms + logic + pilot


def _listing(rows: list[dict], result: str) -> str:
    hit = [f"{r['component']} ({r['mode']})" for r in rows if r["result"] == result]
    return ", ".join(hit)


def _independent(design: Design) -> tuple[bool, str]:
    shared = []
    for group in (design.cards, design.power):
        for name in dict.fromkeys(group.values()):
            served = [c for c in CHANNELS if group[c] == name]
            if len(served) > 1:
                shared.append(f"{name} serves {' and '.join(served)}")
    return not shared, "; ".join(shared) or "Every channel has its own card and supply."


def _no_defeat(d: Design):
    hit = _listing(single_failures(d), "defeats scram")
    return not hit, f"Scram lost if this fails: {hit}." if hit else "Every single failure still scrams on demand."


def _no_spurious(d: Design):
    hit = _listing(single_failures(d), "causes scram")
    return not hit, f"Full scram from: {hit}." if hit else "No single failure scrams the reactor by itself."


# id, parent, level, text, allocated to, design fields it depends on, verification, check
REQUIREMENTS = (
    ("PLT-1", None, "Plant", "Shut the reactor down automatically on high vessel pressure.",
     "I&C, Operations", (), "Analysis AN-001", None),
    ("RPS-1", "PLT-1", "System", "No single failure shall prevent a scram on a valid demand.",
     "I&C, Hardware, Electrical", ("cards", "power", "power_loss"), "Analysis AN-014 (FMEA)", _no_defeat),
    ("RPS-2", "PLT-1", "System", "No single failure shall cause a full scram.",
     "I&C, Electrical, Operations", ("cards", "power", "power_loss"), "Analysis AN-015 (FMEA)", _no_spurious),
    ("RPS-3", "PLT-1", "System", f"Sensor to scram pilot valve response shall be {LIMIT_MS} ms or less.",
     "I&C, FPGA", ("trip_unit", "filter_ms"), "Test VT-031",
     lambda d: (response_ms(d) <= LIMIT_MS, f"Calculated response {response_ms(d)} ms, limit {LIMIT_MS} ms.")),
    ("RPS-4", "PLT-1", "System", "A half scram shall stay sealed in until an operator resets it.",
     "I&C, FPGA, Operations", ("reset", "trip_unit"), "Demonstration VT-042",
     lambda d: (d.reset == "manual", "Operator resets by hand." if d.reset == "manual" else
                "The trip clears itself, so the operator can miss that it happened.")),
    ("RPS-5", "PLT-1", "System", "Hardware shall allow only one channel to be bypassed at a time.",
     "I&C, Software, Operations", ("bypass",), "Test VT-047",
     lambda d: (d.bypass == "keyswitch", "Keyed selector switch allows one bypass." if d.bypass == "keyswitch" else
                "Bypass moves to a software menu, with no hardware interlock.")),
    ("RPS-1.1", "RPS-1", "Subsystem", "Channels shall not share an input card or a power supply.",
     "Hardware, Electrical", ("cards", "power"), "Inspection IN-008", _independent),
    ("RPS-1.2", "RPS-1", "Subsystem", "Loss of power to a channel shall put that channel in trip.",
     "Electrical, FPGA", ("power_loss",), "Test VT-019",
     lambda d: (d.power_loss == "trip", "De-energize to trip." if d.power_loss == "trip" else
                "Channel holds its last state on power loss.")),
    ("RPS-1.3", "RPS-1", "Subsystem", "Non-safety equipment shall not send data into a safety channel.",
     "Software, Hardware", ("display_link",), "Inspection IN-011 (ICD review)",
     lambda d: (d.display_link == "one-way", "One-way link out to the display." if d.display_link == "one-way" else
                "Plant computer can write into the safety cabinet.")),
    ("RPS-3.1", "RPS-3", "Subsystem", f"Input filtering shall add {FILTER_LIMIT_MS} ms or less.",
     "FPGA", ("filter_ms",), "Test VT-032",
     lambda d: (d.filter_ms <= FILTER_LIMIT_MS, f"Filter is set to {d.filter_ms} ms.")),
)


def changed_fields(design: Design) -> list[str]:
    old, new = BASELINE.model_dump(), design.model_dump()
    return [k for k in new if new[k] != old[k]]


def trace(design: Design) -> list[dict]:
    changed = set(changed_fields(design))
    rows: dict[str, dict] = {}
    for rid, parent, level, text, allocated, depends, verification, check in REQUIREMENTS:
        touched = sorted(changed & set(depends))
        ok, evidence = check(design) if check else (True, "Met through the requirements below it.")
        status = "not met" if not ok else "verify again" if touched else "unchanged"
        rows[rid] = {"id": rid, "parent": parent, "level": level, "text": text, "allocated": allocated,
                     "verification": verification, "touched_by": touched, "status": status, "evidence": evidence}
    for row in reversed(list(rows.values())):
        parent = rows.get(row["parent"]) if row["parent"] else None
        if parent and row["status"] != "unchanged" and parent["status"] == "unchanged":
            parent["status"] = "verify again"
    top = rows["PLT-1"]
    if any(r["status"] == "not met" for r in rows.values()):
        top["status"], top["evidence"] = "not met", "A requirement below it is not met."
    return list(rows.values())


def screening(design: Design, rows: list[dict]) -> list[dict]:
    changed = set(changed_fields(design))
    broken = [r["id"] for r in rows if r["status"] == "not met" and r["id"] != "PLT-1"]
    operator = sorted(changed & {"reset", "bypass"})
    digital = design.trip_unit == "fpga"
    tech_spec = sorted(changed & {"trip_unit", "reset", "bypass"})
    names = {"reset": "trip reset", "bypass": "channel bypass", "trip_unit": "trip unit surveillance"}
    return [
        {"question": "Does it adversely affect a design function in the safety analysis report?",
         "yes": bool(broken), "why": f"Not met: {', '.join(broken)}." if broken else "All requirements are met."},
        {"question": "Does it change how operators perform or control the function?", "yes": bool(operator),
         "why": f"Changes {' and '.join(names[f] for f in operator)}." if operator else "Operator actions are kept."},
        {"question": "Does it add logic that all four channels could get wrong together?", "yes": digital,
         "why": "Same FPGA logic in every channel: assess diversity and defense in depth (BTP 7-19)." if digital
         else "No new programmable logic."},
        {"question": "Could it need a Technical Specification change?", "yes": bool(tech_spec),
         "why": f"Affects {', '.join(names[f] for f in tech_spec)}; check the instrumentation LCO and surveillances."
         if tech_spec else "Operability, bypass and surveillance wording still apply."},
    ]


def review(design: Design) -> dict:
    changed = changed_fields(design)
    rows = trace(design)
    failures = single_failures(design)
    questions = screening(design, rows)
    broken = [r for r in rows if r["status"] == "not met" and r["id"] != "PLT-1"]
    if not changed:
        verdict, summary = "baseline", "No change from the installed design."
    elif broken:
        verdict = "return"
        summary = f"Return the package: {len(broken)} requirement{'s' if len(broken) != 1 else ''} not met."
    elif any(q["yes"] for q in questions):
        verdict = "evaluate"
        summary = "Requirements are met. The change still needs a written 10 CFR 50.59 evaluation."
    else:
        verdict, summary = "proceed", "Requirements are met and the change screens out."
    return {"verdict": verdict, "summary": summary, "changed": changed, "requirements": rows,
            "failures": failures, "screening": questions, "response_ms": response_ms(design),
            "reverify": [r["verification"] for r in rows if r["touched_by"]]}


def record(design: Design, title: str) -> str:
    result = review(design)
    lines = [f"# Design change review: {title}", "", result["summary"], "",
             f"Changed from the installed design: {', '.join(result['changed']) or 'nothing'}", "",
             "## Requirements", "", "| ID | Requirement | Allocated to | Verification | Status | Evidence |",
             "|---|---|---|---|---|---|"]
    lines += [f"| {r['id']} | {r['text']} | {r['allocated']} | {r['verification']} | {r['status']} | {r['evidence']} |"
              for r in result["requirements"]]
    lines += ["", "## Single failures that matter", ""]
    bad = [f for f in result["failures"] if f["result"] != "tolerated"]
    lines += [f"- {f['component']} ({f['mode']}): {f['result']}" for f in bad] or ["- None."]
    lines += ["", "## 10 CFR 50.59 screening aid", ""]
    lines += [f"- {q['question']} **{'Yes' if q['yes'] else 'No'}.** {q['why']}" for q in result["screening"]]
    lines += ["", "Invented plant data. An engineer makes the determination.", ""]
    return "\n".join(line.replace("\n", " ") for line in lines)
