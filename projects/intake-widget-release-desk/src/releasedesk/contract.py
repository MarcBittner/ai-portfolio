"""The widget/service contract, its consumers, and the replay that decides whether a change may ship."""
from __future__ import annotations

from copy import deepcopy

VERSION = "1.4.0"

FIELDS = {
    "chief_complaint": {"type": "str", "required": True},
    "symptom_days": {"type": "int", "required": True},
    "allergies": {"type": "str", "required": True},
    "pharmacy": {"type": "str", "required": False},
    "consent": {"type": "bool", "required": True},
    "urgency": {"type": "enum", "required": True, "values": ["routine", "urgent"], "set_by": "service"},
}

CHANGES = {
    "add_language": {"label": "Add an optional preferred_language field", "level": "minor"},
    "rename_complaint": {"label": "Rename chief_complaint to reason_for_visit", "level": "major",
                         "shim": "Accept both names and send both until every consumer has moved."},
    "require_pharmacy": {"label": "Make pharmacy required", "level": "major",
                         "shim": "Keep it optional on the wire and ask for it at the visit when it is missing."},
    "add_same_day": {"label": "Add a same_day urgency level", "level": "major",
                     "shim": "Send same_day as urgent to any consumer that has not declared it."},
    "drop_allergies": {"label": "Remove the allergies field", "level": "major",
                       "shim": "Keep sending it, marked deprecated, until no consumer reads it."},
}

CONSUMERS = [
    {"name": "Patient widget 1.4", "owner": "Application team", "sends": ["chief_complaint", "symptom_days", "allergies", "pharmacy", "consent"], "reads": [], "urgency": None},
    {"name": "Employer app, widget 1.2", "owner": "A customer's team", "sends": ["chief_complaint", "symptom_days", "allergies", "consent"], "reads": [], "urgency": None},
    {"name": "Clinician portal", "owner": "Application team", "sends": [], "reads": ["chief_complaint", "symptom_days", "allergies", "urgency"], "urgency": ["routine", "urgent"]},
    {"name": "Partner record sync", "owner": "Integrations", "sends": [], "reads": ["chief_complaint", "allergies", "urgency"], "urgency": ["routine", "urgent"]},
    {"name": "Intake model pipeline", "owner": "AI engineers", "sends": [], "reads": ["chief_complaint", "symptom_days"], "urgency": None},
]

TYPES = {"str": str, "int": int, "bool": bool, "enum": str}


def validate(payload: dict, fields: dict) -> list[str]:
    problems = [f"unknown field {name}" for name in payload if name not in fields]
    for name, spec in fields.items():
        if spec.get("set_by") == "service":
            continue
        if name not in payload:
            if spec["required"]:
                problems.append(f"missing required field {name}")
        elif type(payload[name]) is not TYPES[spec["type"]]:
            problems.append(f"{name} must be {spec['type']}")
    return problems


def proposed(changes: list[str], shims: list[str]) -> tuple[dict, dict]:
    """Returns the new field table and the old-name aliases the service would accept."""
    fields, aliases = deepcopy(FIELDS), {}
    if "add_language" in changes:
        fields["preferred_language"] = {"type": "str", "required": False}
    if "rename_complaint" in changes:
        fields["reason_for_visit"] = fields.pop("chief_complaint")
        if "rename_complaint" in shims:
            aliases["chief_complaint"] = "reason_for_visit"
    if "require_pharmacy" in changes and "require_pharmacy" not in shims:
        fields["pharmacy"]["required"] = True
    if "add_same_day" in changes:
        fields["urgency"]["values"].append("same_day")
    if "drop_allergies" in changes and "drop_allergies" not in shims:
        del fields["allergies"]
    return fields, aliases


SAMPLE = {"chief_complaint": "sore throat", "symptom_days": 2, "allergies": "none", "pharmacy": "Corner Pharmacy", "consent": True}


def check(changes: list[str], shims: list[str], encounters: list[dict]) -> dict:
    """Replays each consumer's payloads and each stored encounter against the proposed contract."""
    changes = [c for c in CHANGES if c in changes]
    shims = [s for s in shims if s in changes and "shim" in CHANGES[s]]
    fields, aliases = proposed(changes, shims)
    stored = encounters or [{**SAMPLE, "urgency": "urgent"}]
    results = []
    for consumer in CONSUMERS:
        breaks: list[str] = []
        if consumer["sends"]:
            payload = {k: SAMPLE[k] for k in consumer["sends"]}
            for old, new in aliases.items():
                if old in payload:
                    payload[new] = payload.pop(old)
            breaks += [f"request rejected: {p}" for p in validate(payload, fields)]
        if consumer["reads"]:
            for enc in stored:
                out = {k: v for k, v in enc.items() if k in fields}
                for old, new in aliases.items():
                    if old in enc:
                        out[new] = out[old] = enc[old]
                if "add_same_day" in changes and enc.get("urgency") == "urgent":
                    declared = consumer["urgency"] and "same_day" in consumer["urgency"]
                    out["urgency"] = "urgent" if "add_same_day" in shims and not declared else "same_day"
                for name in consumer["reads"]:
                    if name not in out:
                        breaks.append(f"reads {name}, which the response no longer carries")
                if "urgency" in consumer["reads"] and out.get("urgency") not in consumer["urgency"]:
                    breaks.append(f"cannot handle urgency value {out.get('urgency')}")
        results.append({"name": consumer["name"], "owner": consumer["owner"], "breaks": sorted(set(breaks))})
    broken = [r for r in results if r["breaks"]]
    levels = [("minor" if c in shims else CHANGES[c]["level"]) for c in changes]
    bump = "major" if broken or "major" in levels else "minor" if levels else "none"
    major, minor, _ = (int(x) for x in VERSION.split("."))
    version = {"major": f"{major + 1}.0.0", "minor": f"{major}.{minor + 1}.0", "none": VERSION}[bump]
    plan = []
    if changes and not broken:
        plan.append(f"Ship the service as {version}; old widgets keep working.")
        plan += [f"{CHANGES[s]['shim']} Remove it in a later major version." for s in shims]
        if shims:
            plan.append("Tell each owner the date the old shape goes away; remove it after their replay passes without it.")
    return {"version": version, "bump": bump, "release": "blocked" if broken else "clear" if changes else "nothing to ship",
            "consumers": results, "replayed": len(stored), "plan": plan,
            "shims_available": [c for c in changes if "shim" in CHANGES[c] and c not in shims]}
