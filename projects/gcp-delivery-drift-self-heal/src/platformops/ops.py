from __future__ import annotations

from .catalog import SERVICES

MINUTES = 60

RULES = {
    "etl-freshness": {"signal": "orders ETL: minutes since last good load", "threshold": 30, "for_minutes": 3, "baseline": 6, "unit": "min", "severity": "SEV2"},
    "ingest-5xx": {"signal": "ingest-api: 5xx share of requests", "threshold": 2.0, "for_minutes": 3, "baseline": 0.2, "unit": "%", "severity": "SEV2"},
    "agent-tool-failures": {"signal": "AI agent: tool calls that fail", "threshold": 15.0, "for_minutes": 3, "baseline": 2.0, "unit": "%", "severity": "SEV2"},
}

LADDER = [("Platform on-call (primary)", 5), ("Platform on-call (secondary)", 5), ("Engineering manager", 10)]

SCENARIOS = {
    "etl-stalled": {
        "title": "Orders pipeline stops loading", "rule": "etl-freshness", "start": 20, "fault": 4.0,
        "remedy": "Re-run the missed partitions of the orders ETL (idempotent, bounded to 6 partitions)", "heals": True, "away": [],
    },
    "bad-revision": {
        "title": "A new Cloud Run revision returns errors", "rule": "ingest-5xx", "start": 25, "fault": 7.0,
        "remedy": "Send 100% of traffic back to the previous revision (ingest-api-00041)", "heals": True, "away": [],
    },
    "agent-quota": {
        "title": "The AI agent's search tool is failing", "rule": "agent-tool-failures", "start": 15, "fault": 38.0,
        "remedy": "Switch retrieval to the cached index while Vertex AI Search is unavailable", "heals": False, "away": ["Platform on-call (primary)"],
    },
    "quiet": {"title": "A normal hour", "rule": "etl-freshness", "start": None, "fault": 0.0, "remedy": "", "heals": True, "away": []},
}


def _noise(i: int, seed: int) -> float:
    x = (i * 2654435761 + seed * 40503) & 0xFFFFFFFF
    return ((x >> 8) % 1000) / 1000 - 0.5


def series(key: str, fixed_at: int | None = None) -> list[float]:
    sc = SCENARIOS[key]
    rule = RULES[sc["rule"]]
    base, seed = rule["baseline"], sum(map(ord, key))
    out = []
    for m in range(MINUTES):
        v = base * (1 + 0.25 * _noise(m, seed))
        if sc["start"] is not None and m >= sc["start"] and (fixed_at is None or m < fixed_at):
            if rule["unit"] == "min":
                v = base + (m - sc["start"]) * sc["fault"]
            else:
                v = sc["fault"] * (1 + 0.1 * _noise(m, seed))
        out.append(round(v, 2))
    return out


def first_breach(values: list[float], rule: dict, after: int = 0) -> int | None:
    run = 0
    for m in range(after, len(values)):
        run = run + 1 if values[m] > rule["threshold"] else 0
        if run >= rule["for_minutes"]:
            return m
    return None


def covered(values: list[float], rule: dict, start: int, minutes: int) -> bool:
    return all(v <= rule["threshold"] for v in values[start:start + minutes])


def run(key: str) -> dict:
    sc = SCENARIOS[key]
    rule = RULES[sc["rule"]]
    raw = series(key)
    t_detect = first_breach(raw, rule)
    events = []
    if t_detect is None:
        return {"key": key, "title": sc["title"], "rule": {"id": sc["rule"], **rule}, "series": raw, "fixed_series": None, "detected_at": None, "events": [],
                "outcome": "No alert: the signal stayed under its threshold all hour.", "self_healed": False, "paged": None}
    events.append({"minute": t_detect, "who": "alert rule", "what": f"{rule['signal']} above {rule['threshold']}{rule['unit']} for {rule['for_minutes']} minutes"})
    t_fix = t_detect + 1
    events.append({"minute": t_fix, "who": "auto-remediation", "what": sc["remedy"]})
    shown = series(key, fixed_at=t_fix + 1 if sc["heals"] else None)
    t_check = t_fix + 5
    healed = sc["heals"] and covered(shown, rule, t_fix + 2, 3)
    if healed:
        events.append({"minute": t_check, "who": "verification", "what": "Signal back under its threshold; the incident closes itself and a ticket with the evidence is filed"})
        return {"key": key, "title": sc["title"], "rule": {"id": sc["rule"], **rule}, "series": raw, "fixed_series": shown, "detected_at": t_detect, "events": events,
                "outcome": f"Self-healed {t_check - t_detect} minutes after detection. Nobody was paged.", "self_healed": True, "paged": None}
    events.append({"minute": t_check, "who": "verification", "what": "Signal still over its threshold after the automatic fix; escalating to a person"})
    t, paged, acked = t_check, None, t_check
    for who, wait in LADDER:
        events.append({"minute": t, "who": "pager", "what": f"Page {who}"})
        if who in sc["away"]:
            events.append({"minute": t + wait, "who": "pager", "what": f"{who} did not acknowledge in {wait} minutes; next level"})
            t += wait
            continue
        events.append({"minute": t + 2, "who": who, "what": "Acknowledged. Runbook and the evidence from the failed fix are attached to the page."})
        paged, acked = who, t + 2
        break
    return {"key": key, "title": sc["title"], "rule": {"id": sc["rule"], **rule}, "series": raw, "fixed_series": shown, "detected_at": t_detect, "events": events,
            "outcome": f"The automatic fix did not work. {paged} took it {acked - t_detect} minutes after detection{', with the primary away' if sc['away'] else ''}.", "self_healed": False, "paged": paged}


def coverage() -> list[dict]:
    rows = []
    for s in SERVICES:
        gaps = []
        if not s["alerts"] and s["kind"] == "cloud-run":
            gaps.append("no alert rule")
        if not s["runbook"]:
            gaps.append("no runbook")
        if len(s["deployers"]) < 2:
            gaps.append("only one person can deploy it")
        rows.append({"service": s["id"], "kind": s["kind"], "deployers": s["deployers"], "alerts": s["alerts"], "runbook": s["runbook"], "gaps": gaps})
    return rows
