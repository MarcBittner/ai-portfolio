"""Collector, queue and parser with three injected faults, and the ledger that finds them
without being told they exist."""

from . import data

FAULTS = {
    "queue_drop": {"feed": ("builder", "endpoint"), "fix": "Re-read the missing range from the sensor's local buffer"},
    "schema_change": {"feed": ("lawfirm", "identity"), "fix": "Map the renamed field in the parser and replay the dead letters"},
    "silent_connector": {"feed": ("clinic", "cloud"), "fix": "Restart the connector and backfill from the provider"},
}


def deliver(sent: list[dict], repaired: set[str]) -> tuple[list[dict], list[dict]]:
    """Returns (parsed events, dead letters)."""
    parsed, dead = [], []
    for e in sent:
        key = (e["customer"], e["feed"])
        if key == ("builder", "endpoint") and 29 <= e["seq"] <= 38 and "queue_drop" not in repaired:
            continue
        if key == ("clinic", "cloud") and e["seq"] > 40 and "silent_connector" not in repaired:
            continue
        if key == ("lawfirm", "identity") and e["seq"] > 42 and "schema_change" not in repaired:
            dead.append({**{k: v for k, v in e.items() if k != "result"}, "outcome": e.get("result"), "error": "required field 'result' is missing"})
            continue
        parsed.append(e)
    return parsed, dead


def _ranges(numbers: list[int]) -> str:
    out: list[list[int]] = []
    for n in numbers:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in out)


def ledger(sent: list[dict], parsed: list[dict], dead: list[dict]) -> list[dict]:
    """Per feed: sent = parsed + dead-lettered + missing. The sensor's last sequence number is
    the only thing taken from the sending side; a gap check alone would miss a lost tail."""
    rows = []
    for c in data.CUSTOMERS:
        for f in data.FEEDS:
            last_sent = max(e["seq"] for e in sent if (e["customer"], e["feed"]) == (c, f))
            got = {e["seq"] for e in parsed if (e["customer"], e["feed"]) == (c, f)}
            bad = {e["seq"] for e in dead if (e["customer"], e["feed"]) == (c, f)}
            missing = sorted(set(range(1, last_sent + 1)) - got - bad)
            seen = max(got | bad, default=0)
            if bad:
                kind, detail = "schema_change", f"{len(bad)} events dead-lettered since #{min(bad)}: {next(d['error'] for d in dead if d['seq'] in bad)}"
            elif missing and seen < last_sent:
                kind, detail = "silent_connector", f"nothing received after #{seen}; the sensor is at #{last_sent}"
            elif missing:
                kind, detail = "queue_drop", f"sequence gap: #{_ranges(missing)} never arrived"
            else:
                kind, detail = None, "complete"
            rows.append({"customer": c, "feed": f, "sent": last_sent, "parsed": len(got), "dead": len(bad), "missing": len(missing), "fault": kind, "detail": detail})
    return rows
