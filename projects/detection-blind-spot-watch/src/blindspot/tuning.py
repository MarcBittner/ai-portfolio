"""An analyst escalation becomes a rule change. A model or a person proposes the exclusion;
the regression suite and a replay of the day decide whether it may ship."""

import copy
import json

from . import data, gateway, rules

TICKET = (
    "SOC escalation: the LSASS rule paged us 9 times overnight across all three customers. Every time it was the "
    "nightly backup tool, process vaultsync.exe, signer 'Vaultsync Ltd', installed in 'C:\\Program Files\\Vaultsync\\'. Please stop the noise."
)

PRESETS = {
    "by_name": {"label": "Ignore anything named vaultsync.exe", "exclude": {"process": "vaultsync.exe"}},
    "by_signer": {"label": "Ignore anything signed by Vaultsync Ltd", "exclude": {"signer": data.BACKUP["signer"]}},
    "narrow": {"label": "Ignore it only when name, signer and install folder all match", "exclude": {k: data.BACKUP[k] for k in rules.FIELDS}},
}

SYSTEM = (
    "You tune a SIEM rule. Reply with one JSON object only, no prose: the exclusion to add. Allowed keys: process, signer, path. "
    "All keys you include must match for an event to be ignored. Make it as narrow as possible so an attacker cannot hide behind it."
)


def check(exclude: dict, current: list[dict], events: list[dict]) -> dict:
    valid = bool(exclude) and all(k in rules.FIELDS and isinstance(v, str) for k, v in exclude.items())
    if not valid:
        return {"pass": False, "exclude": exclude, "checks": [{"check": "Uses only process, signer, path", "ok": False, "detail": "not a usable exclusion"}], "rules": current, "before": 0, "after": 0}
    changed = copy.deepcopy(current)
    rule = next(r for r in changed if r["id"] == "lsass_read")
    rule["exclude"].append(exclude)
    checks = []
    for name, event, must in rules.LSASS_TESTS:
        fired = rules.matches(rule, {"feed": "endpoint", **event})
        checks.append({"check": name, "ok": fired == must, "detail": "alerts" if fired else "no alert"})
    before, after = rules.alerts(current, events), rules.alerts(changed, events)
    real = lambda found: {(a["customer"], a["subject"], a["rule"]) for a in found if not a["false_positive"]}  # noqa: E731
    noise = lambda found: sum(a["false_positive"] for a in found)  # noqa: E731
    checks.append({"check": "Replay: no real alert disappears", "ok": real(before) <= real(after), "detail": f"{len(real(after))} real alerts"})
    checks.append({"check": "Replay: false alerts go down", "ok": noise(after) < noise(before), "detail": f"{noise(before)} to {noise(after)}"})
    return {"pass": all(c["ok"] for c in checks), "exclude": exclude, "checks": checks, "rules": changed, "before": noise(before), "after": noise(after)}


def propose(current: list[dict], events: list[dict], visitor: str = "") -> dict:
    answer = gateway.chat(SYSTEM, TICKET + "\nExample reply: " + json.dumps({"process": "x.exe", "signer": "Y"}), max_tokens=80, visitor=visitor)
    body = gateway.json_obj(answer["text"]) if answer else None
    rejected, why = None, "the model did not answer in time" if not answer else "the model answer was not JSON"
    if body is not None:
        result = check(body, current, events)
        by = f"model ({answer['label']}, tier {answer['tier']})"
        if result["pass"]:
            return {**result, "source": by, "rejected": None, "why": ""}
        rejected, why = {"by": by, "exclude": body, "failed": [c["check"] for c in result["checks"] if not c["ok"]]}, "the model proposal failed the regression gate"
    return {**check(PRESETS["narrow"]["exclude"], current, events), "source": "rule template", "rejected": rejected, "why": why}
