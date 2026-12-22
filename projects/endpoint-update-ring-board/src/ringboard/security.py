from .fleet import REGIONS, RELEASES, Fleet, Refused
from .policy import PLATFORMS

CHECKS = {"encryption": "Disk encrypted with the recovery key escrowed", "patched": "Latest OS update installed",
          "edr": "Endpoint detection agent reporting"}
MAX_BLOCK_PCT = 2.0


def controls(fleet: Fleet) -> list[dict]:
    rows = []
    for p in PLATFORMS:
        devices = [d for d in fleet.devices if d.platform == p]
        total = len(devices)
        rows.append({"platform": RELEASES[p][0], "devices": total,
                     "encrypted_pct": round(100 * sum(d.encrypted for d in devices) / total, 1),
                     "escrowed_pct": round(100 * sum(d.escrowed for d in devices) / total, 1),
                     "edr_pct": round(100 * sum(d.edr for d in devices) / total, 1),
                     "patched_pct": fleet.compliance(p)["pct"]})
    return rows


def slas(fleet: Fleet) -> list[dict]:
    rows = []
    for p in PLATFORMS:
        severity = RELEASES[p][2]
        due = fleet.policy["vulnerability_sla_days"][severity]
        exposed = sum(d.platform == p and not d.installed for d in fleet.devices)
        state = "Past SLA" if fleet.day > due and exposed else "Inside SLA"
        rows.append({"platform": RELEASES[p][0], "severity": severity, "due_day": due,
                     "days_left": due - fleet.day, "exposed": exposed, "state": state})
    return rows


def conditional_access(fleet: Fleet, require: list[str], mode: str) -> dict:
    """What a device-trust rule would do before anyone is locked out."""
    if mode not in ("report-only", "enforce"):
        raise Refused("Mode must be report-only or enforce.")
    require = [c for c in require if c in CHECKS]
    if not require:
        raise Refused("Choose at least one requirement.")

    def fails(d):
        return (("encryption" in require and not d.escrowed) or ("patched" in require and not d.installed)
                or ("edr" in require and not d.edr))

    blocked = [d for d in fleet.devices if fails(d)]
    pct = round(100 * len(blocked) / len(fleet.devices), 1)
    by_region = [{"region": r, "blocked": sum(d.region == r for d in blocked)} for r, _ in REGIONS]
    safe = pct <= MAX_BLOCK_PCT
    if mode == "enforce" and not safe:
        verdict = (f"Refused: enforcing now would lock out {len(blocked)} devices ({pct}%). "
                   f"The limit is {MAX_BLOCK_PCT:.0f}%. Run it report-only and fix these first.")
    elif mode == "enforce":
        verdict = f"Safe to enforce: {len(blocked)} devices ({pct}%) would be blocked."
    else:
        verdict = f"Report only: {len(blocked)} devices ({pct}%) would be blocked. Nobody is locked out."
    return {"blocked": len(blocked), "pct": pct, "by_region": by_region, "verdict": verdict,
            "allowed": mode == "report-only" or safe}


def escrow_keys(fleet: Fleet) -> int:
    missing = [d for d in fleet.devices if d.encrypted and not d.escrowed and d.reachable]
    for d in missing:
        d.escrowed = True
    fleet.note(f"Re-escrowed recovery keys on {len(missing)} reachable devices.")
    return len(missing)
