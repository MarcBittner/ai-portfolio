"""What the reading agent may do. Anything not granted is refused and logged."""

from .data import CASES

GRANTED = {"read_source": "read the legacy source", "read_cases": "read recorded runs, person ids masked"}
REFUSED = {
    "write_source": "the legacy system is read only",
    "publish_spec": "only a person can approve and publish",
    "read_person": "personal data is outside this task",
}


def call(name):
    if name not in GRANTED:
        return {"tool": name, "allowed": False, "why": REFUSED.get(name, "no such tool is granted")}
    if name == "read_source":
        return {"tool": name, "allowed": True, "result": "rules.bas, schema.sql"}
    sample = {**CASES[13]["input"], "requester": {"id": "***"}, "approver": {"id": "***"}}
    return {"tool": name, "allowed": True, "result": sample}
