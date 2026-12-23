from .issues import ISSUES, check
from .model import MAX_FALSE_PER_100, MIN_ACRES_HOUR, MIN_HOURS, MIN_MARGIN_M, SENSORS, Design
from .release import evaluate

REQUIREMENTS = [
    {
        "id": "REQ-1",
        "text": f"The machine shall stop for a person in its path with at least {MIN_MARGIN_M:.1f} m to spare.",
        "why": "Hazard: the implement reaches a person. Area of ISO 18497 and ISO 26262.",
        "method": "Track test per condition",
    },
    {
        "id": "REQ-2",
        "text": f"The machine shall make no more than {MAX_FALSE_PER_100:.1f} false stops per 100 acres.",
        "why": "Each false stop needs a person to walk to the machine.",
        "method": "Field trial log",
    },
    {
        "id": "REQ-3",
        "text": f"The machine shall till at least {MIN_ACRES_HOUR:.0f} acres per hour with a 40 ft implement.",
        "why": "The season is short.",
        "method": "Analysis, confirmed in field trial",
    },
    {
        "id": "REQ-4",
        "text": f"Each released condition shall have at least {MIN_HOURS} hours of field evidence.",
        "why": "Sensor limits show up only with exposure. Area of ISO/PAS 21448.",
        "method": "Field log review",
    },
]


def markdown(design: Design, accepted: list[str]) -> str:
    result = evaluate(design)
    lines = [
        "# Obstacle stop for operator-free tillage",
        "",
        "Invented example. Not a safety case.",
        "",
        "## Concept of operations",
        "A grower starts the tractor at the field edge and leaves. The tractor tills the field, turns at the",
        "headlands and stops for a person or obstacle. The grower gets an alert and decides what happens next.",
        "",
        "## Design under test",
        f"{SENSORS[design.sensors]}, {design.speed_mph:g} mph, {design.frames} frames to confirm.",
        f"{result['acres_per_hour']} acres per hour.",
        "",
        "## Requirements and test plan",
        "| ID | Requirement | Reason | Qualification method |",
        "|---|---|---|---|",
    ]
    lines += [f"| {r['id']} | {r['text']} | {r['why']} | {r['method']} |" for r in REQUIREMENTS]
    taken = [i for i in ISSUES if i["id"] in accepted]
    lines += [f"| {i['id']} | {i['text']} | {i['root_cause']} | {i['method']} |" for i in taken]
    lines += ["", f"## Release decision: {result['decision']}"]
    lines += ["| Condition | Verdict | Open reasons |", "|---|---|---|"]
    for c in result["conditions"]:
        lines.append(f"| {c['condition']} | {c['verdict']} | {'; '.join(c['reasons']) or 'none'} |")
    failing = [c for c in (check(i, design) for i in taken) if c["result"] == "Fail"]
    lines += ["", "## Open field requirements"]
    lines += [f"- {c['id']}: {c['value']} {c['unit']}, limit {c['limit']}" for c in failing] or ["- none"]
    return "\n".join(lines) + "\n"
