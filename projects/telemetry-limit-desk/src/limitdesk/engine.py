"""Stream the samples in time order through the rules; group alerts into issues; score against the planted faults."""

import math

from .fleet import CHANNELS, FAULTS, SECONDS, UNITS, USUAL

KINDS = {"above": "goes above", "below": "goes below", "rise": "rises faster than (per 30 s)", "silent": "is silent for (s)"}
SEVERITIES = ["warning", "critical"]
GROUP_GAP = 120
RISE_WINDOW = 30

DEFAULT_RULES = [
    {"channel": "board_temp", "kind": "above", "limit": 50, "hold": 0, "severity": "critical"},
    {"channel": "bus_voltage", "kind": "below", "limit": 26, "hold": 0, "severity": "critical"},
]


class RuleError(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(f'field "{field}": {message}')
        self.field = field


def check_rules(rules: object) -> list[dict]:
    if not isinstance(rules, list) or not 1 <= len(rules) <= 12:
        raise RuleError("rules", "send between 1 and 12 rules")
    clean = []
    for i, rule in enumerate(rules):
        name = f"rules[{i}]"
        if not isinstance(rule, dict):
            raise RuleError(name, "is not a rule")
        for key, allowed in (("channel", CHANNELS), ("kind", KINDS), ("severity", SEVERITIES)):
            if not isinstance(rule.get(key), str) or rule[key] not in allowed:
                raise RuleError(f"{name}.{key}", f"must be one of {', '.join(allowed)}")
        for key, low, high in (("limit", -1e6, 1e6), ("hold", 0, 120)):
            value = rule.get(key)
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                raise RuleError(f"{name}.{key}", f"must be a number from {low:g} to {high:g}")
        if rule["kind"] == "silent" and not 1 <= rule["limit"] <= 300:
            raise RuleError(f"{name}.limit", "silence must be from 1 to 300 seconds")
        clean.append({k: rule[k] for k in ("channel", "kind", "limit", "hold", "severity")})
    return clean


def breaches(series: list[float | None], rule: dict) -> list[bool]:
    out, last_seen = [], 0
    for t, value in enumerate(series):
        if rule["kind"] == "silent":
            if value is not None:
                last_seen = t
            out.append(t - last_seen >= rule["limit"])
        elif value is None:
            out.append(False)
        elif rule["kind"] == "above":
            out.append(value > rule["limit"])
        elif rule["kind"] == "below":
            out.append(value < rule["limit"])
        else:
            then = series[t - RISE_WINDOW] if t >= RISE_WINDOW else None
            out.append(then is not None and value - then > rule["limit"])
    return out


def alerts_for(data: dict, rules: list[dict]) -> list[dict]:
    """An alert opens after `hold` seconds of unbroken breach and closes after 10 quiet seconds."""
    alerts = []
    for unit in UNITS:
        for index, rule in enumerate(rules):
            run = quiet = 0
            open_alert = None
            for t, bad in enumerate(breaches(data[unit][rule["channel"]], rule)):
                run, quiet = (run + 1, 0) if bad else (0, quiet + 1)
                if open_alert is None and bad and run > rule["hold"]:
                    open_alert = {"unit": unit, "rule": index, "channel": rule["channel"], "severity": rule["severity"], "start": t, "end": None}
                    alerts.append(open_alert)
                elif open_alert is not None and quiet >= 10:
                    open_alert["end"] = t - 9
                    open_alert = None
    return sorted(alerts, key=lambda a: (a["start"], a["unit"], a["rule"]))


def first_movers(data: dict, unit: str, until: int) -> list[dict]:
    """Channels outside their usual band for 8 s in a row before `until`, earliest first."""
    moved = []
    for channel, series in data[unit].items():
        middle, spread = USUAL[channel]
        run = 0
        for t, value in enumerate(series[: until + 1]):
            run = run + 1 if value is None or abs(value - middle) > spread else 0
            if run >= 8:
                moved.append({"channel": channel, "since": t - 7, "silent": value is None})
                break
    return sorted(moved, key=lambda m: m["since"])


def issues_for(data: dict, alerts: list[dict]) -> list[dict]:
    issues: list[dict] = []
    newest: dict[str, dict] = {}
    for alert in alerts:
        issue = newest.get(alert["unit"])
        if issue is None or alert["start"] - issue["last"] > GROUP_GAP:
            issue = {"id": f"{alert['unit']}@{alert['start']}", "unit": alert["unit"], "start": alert["start"], "last": alert["start"], "severity": "warning", "alerts": []}
            newest[alert["unit"]] = issue
            issues.append(issue)
        issue["alerts"].append(alert)
        issue["last"] = max(issue["last"], alert["start"], SECONDS if alert["end"] is None else alert["end"])
        if alert["severity"] == "critical":
            issue["severity"] = "critical"
    for issue in issues:
        issue["moved"] = first_movers(data, issue["unit"], min(issue["start"] + 60, SECONDS - 1))
    return issues


def score(issues: list[dict]) -> dict:
    faults, used = [], set()
    for fault in FAULTS:
        hit = next((i for i in issues if i["unit"] == fault["unit"] and any(a["start"] >= fault["start"] for a in i["alerts"])), None)
        delay = None
        if hit:
            used.add(hit["id"])
            delay = min(a["start"] for a in hit["alerts"] if a["start"] >= fault["start"]) - fault["start"]
        faults.append({**fault, "delay": delay})
    return {"faults": faults, "caught": sum(f["delay"] is not None for f in faults), "false_issues": len([i for i in issues if i["id"] not in used])}


def prometheus(rules: list[dict]) -> str:
    lines = ["groups:", "- name: fleet-limits", "  rules:"]
    for i, r in enumerate(rules):
        c, limit = r["channel"], f"{r['limit']:g}"
        if r["kind"] == "silent":
            seconds = max(int(r["limit"]), 1)
            expr = f"count_over_time({c}[1h]) > 0 unless count_over_time({c}[{seconds}s]) > 0"
        elif r["kind"] == "rise":
            expr = f"delta({c}[{RISE_WINDOW}s]) > {limit}"
        else:
            expr = f"{c} {'>' if r['kind'] == 'above' else '<'} {limit}"
        lines += [f"  - alert: {c}_{r['kind']}_{i + 1}", f"    expr: {expr}", f"    for: {int(r['hold'])}s", f"    labels: {{severity: {r['severity']}}}"]
    return "\n".join(lines) + "\n"


def replay(data: dict, rules: object) -> dict:
    clean = check_rules(rules)
    alerts = alerts_for(data, clean)
    issues = issues_for(data, alerts)
    return {"alerts": len(alerts), "issues": issues, "score": score(issues), "prometheus": prometheus(clean)}
