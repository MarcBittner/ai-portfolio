"""Portfolio numbers: what was removed, which causes recur, who is exposed before they write in."""

from . import simulate
from .data import ACCOUNTS, MINUTES, PLANS, TICKETS
from .pipeline import ANALYSES, health, minutes_saved

ASSETS = {
    "sample_rate_missing": ("Raw audio needs sample_rate", "stream(encoding='mulaw', sample_rate=8000)"),
    "sample_rate_mismatch": ("Match sample_rate to the recording", "ffprobe -show_streams call.wav | grep sample_rate"),
    "language_mismatch": ("Set language for non-English audio", "stream(language='es')  # default is en"),
    "keepalive_missing": ("Keep the socket alive during silence", "every 5 s: ws.send({'type': 'KeepAlive'})"),
    "latency_config": ("Cut first-word latency", "interim_results=True, endpointing_ms=300"),
    "model_retired": ("Move off retired models", "model='general-v2'"),
}
MIN_TICKETS, MIN_ACCOUNTS = 3, 2


def removed() -> dict:
    auto = [a for a in ANALYSES.values() if a["route"] == "auto"]
    assisted = [a for a in ANALYSES.values() if a["route"] == "human" and a["replay"]["verified"]]
    mins = sum(minutes_saved(a) for a in ANALYSES.values())
    return {"tickets": len(ANALYSES), "auto": len(auto), "human": len(ANALYSES) - len(auto),
            "assisted_with_verified_fix": len(assisted), "minutes_saved": round(mins),
            "hours_saved": round(mins / 60, 1),
            "auto_minutes": round(sum(MINUTES[a["classification"]["category"]] for a in auto)),
            "assumption": "Minutes per ticket by cause are assumptions in data.py (MINUTES). Auto tickets save all of them; "
                          "human tickets with a verified fix and draft save 40%."}


def proactive() -> list[dict]:
    """Replay each quiet account's recent request: the same misconfiguration, found before a ticket."""
    out = []
    for aid, acct in ACCOUNTS.items():
        if "recent" not in acct:
            continue
        s = simulate.SAMPLES[acct["sample"]]
        req = {"encoding": s["encoding"], "sample_rate": s["rate"], "language": s["lang"], **acct["recent"]}
        res = simulate.run(req, acct["sample"], acct["plan"])
        if not res["ok"]:
            out.append({"account": aid, "name": acct["name"], "plan": acct["plan"], "health": health(aid),
                        "cause": res["cause"], "message": res["message"]})
    return out


def recurring() -> dict:
    groups: dict[str, dict] = {}
    for t in TICKETS:
        a = ANALYSES[t["id"]]
        cause = a["replay"]["cause"]
        if cause in ASSETS and a["agree"]:
            g = groups.setdefault(cause, {"cause": cause, "tickets": [], "accounts": set()})
            g["tickets"].append(t["id"])
            g["accounts"].add(t["account"])
    exposed = proactive()
    fixes = []
    for cause, g in groups.items():
        if len(g["tickets"]) >= MIN_TICKETS and len(g["accounts"]) >= MIN_ACCOUNTS:
            title, snippet = ASSETS[cause]
            fixes.append({"cause": cause, "tickets": g["tickets"], "accounts": len(g["accounts"]), "asset": title,
                          "snippet": snippet, "minutes_per_ticket": MINUTES[cause],
                          "minutes_if_self_served": MINUTES[cause] * len(g["tickets"]),
                          "outreach": [e for e in exposed if e["cause"] == cause]})
    fixes.sort(key=lambda f: -len(f["tickets"]))
    return {"rule": f"A cause seen in at least {MIN_TICKETS} tickets from at least {MIN_ACCOUNTS} accounts becomes a self-serve asset.",
            "fixes": fixes, "exposed": exposed, "plans": PLANS}
