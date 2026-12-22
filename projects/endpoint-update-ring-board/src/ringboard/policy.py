import json
from pathlib import Path

PATH = Path(__file__).with_name("policy.json")
RINGS = ["pilot", "early", "broad", "final"]
PLATFORMS = ["macos", "windows", "linux", "mobile"]


def load() -> dict:
    return json.loads(PATH.read_text())


def _number(v, low, high) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and low <= v <= high


def _section(parent, key) -> dict:
    v = parent.get(key)
    return v if isinstance(v, dict) else {}


def check(p) -> list[str]:
    """The review gate for the policy file: the same rules run in the tests and on the page."""
    if not isinstance(p, dict):
        return ["The policy must be a JSON object."]
    errors = []
    if p.get("rings") != RINGS:
        errors.append("Rings must be pilot, early, broad, final, in that order.")
    gates = _section(p, "gates")
    if not _number(gates.get("max_fault_pct"), 0, 5):
        errors.append("max_fault_pct must be between 0 and 5.")
    if not _number(gates.get("min_installed_pct"), 50, 100):
        errors.append("min_installed_pct must be between 50 and 100.")
    soak = _section(p, "soak_days")
    for ring in RINGS[:-1]:
        if not _number(soak.get(ring), 1, 30):
            errors.append(f"soak_days.{ring} must be at least 1 day.")
    if not _number(_section(p, "exceptions").get("max_days"), 1, 90):
        errors.append("exceptions.max_days must be 1 to 90: no open-ended exceptions.")
    releases = _section(p, "releases")
    for name in PLATFORMS:
        r = _section(releases, name)
        if not _number(r.get("target_pct"), 80, 100):
            errors.append(f"{name}: target_pct must be 80 to 100.")
        if not _number(r.get("deadline_day"), 1, 60):
            errors.append(f"{name}: deadline_day must be 1 to 60.")
        if r.get("rollback_tested") is not True:
            errors.append(f"{name}: a release needs a tested rollback before it can ship.")
    sla = _section(p, "vulnerability_sla_days")
    crit, high, med = sla.get("critical"), sla.get("high"), sla.get("medium")
    if not (all(_number(v, 1, 180) for v in (crit, high, med)) and crit <= high <= med):
        errors.append("vulnerability_sla_days must rise from critical to high to medium.")
    return errors
