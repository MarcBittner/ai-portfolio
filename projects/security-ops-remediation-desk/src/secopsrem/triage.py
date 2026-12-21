"""Score alerts from observable signals only, group them into cases, word a checked analyst note."""

import re

from secopsrem import model
from secopsrem.fleet import SENSITIVE, Fleet

TRUSTED = {"MDM Vendor", "RemoteHelp Inc", "PasswordMgr Inc", "Office Vendor", "System"}
EXPECTED = {  # (process, dept) pairs that are normal work, by role not by host
    ("git", "eng"), ("main.test", "eng"), ("RemoteHelp", "it"), ("remediate.sh", "*"), ("remediate.ps1", "*"),
    ("PasswordMgrHelper", "*"), ("OfficeUpdate", "*"),
}
RISKY_PARENTS = {"browser", "mail_client", "archive"}
VERDICT_BANDS = [(6, "contain"), (3, "investigate"), (0, "needs_info")]
PLAYBOOK = {
    "contain": ["Isolate the device from the network (keeps the sensor connected).", "Revoke the owner's IdP sessions and refresh tokens.",
                "Kill the process and collect a triage package before reimaging."],
    "investigate": ["Collect a triage package from the device.", "Ask the owner what they were doing at that time.",
                    "Pull the owner's sign-in log for the same hour."],
    "needs_info": ["Check the change calendar and the owner's manager for a planned reason.", "Re-score if a second signal appears within the hour."],
    "close": ["Close with the matching ticket or expected-tool rule recorded."],
}
NUM = re.compile(r"\d+(?:\.\d+)?")


def _change(alert: dict, fl: Fleet) -> dict | None:
    return next((c for c in fl.changes if c["device"] == alert["device"] and c["ts"] <= alert["ts"] <= c["until"]), None)


def signals(alert: dict, fl: Fleet) -> list[dict]:
    p, out = alert["proc"], []

    def s(name: str, w: int, why: str) -> None:
        out.append({"signal": name, "weight": w, "why": why})

    if p["signer"] == "none":
        s("unsigned", 2, "binary has no valid signature")
    elif p["signer"] in TRUSTED:
        s("trusted_signer", -2, f"signed by {p['signer']}")
    if p["parent"] in RISKY_PARENTS:
        s("risky_parent", 1, f"launched from {p['parent']}")
    elif p["parent"] == "mdm_agent":
        s("managed_parent", -2, "launched by the device management agent")
    elif p["parent"] == "mcp_server":
        s("agent_tool_parent", 1, "spawned by a local MCP server")
    if alert["target"] in SENSITIVE:
        s("sensitive_target", 3, f"touched {alert['target'].replace('_', ' ')}")
    if alert["persistence"]:
        s("persistence", 2, "wrote a startup entry")
    if alert["egress_rare"]:
        s("rare_egress", 2, "connected to a domain nobody in the fleet has used")
    geo = [e for e in alert["idp"] if e["kind"] == "session_new_geo" and 0 <= e["ts"] - alert["ts"] <= 20]
    if geo:
        s("session_new_geo", 3, f"IdP session from a new country ({geo[0]['country']}) {geo[0]['ts'] - alert['ts']} minutes later")
    burst = [e for e in alert["idp"] if e["kind"] == "mfa_denied_burst"]
    if burst:
        s("mfa_fatigue", 2, f"{burst[0]['denied']} MFA pushes denied before one was accepted")
    ch = _change(alert, fl)
    if ch:
        s("change_ticket", -4, f"covered by {ch['ticket']} ({ch['kind'].replace('_', ' ')})")
    if (p["name"], alert["dept"]) in EXPECTED or (p["name"], "*") in EXPECTED:
        s("expected_tool", -3, f"normal for {alert['dept']}")
    elif p["signer"] in TRUSTED and p["name"] == "RemoteHelp":
        s("unexpected_tool", 2, f"remote-access tool not used by {alert['dept']}")
    return out


def verdict(score: int) -> str:
    return next((v for floor, v in VERDICT_BANDS if score >= floor), "close")


def score_alert(alert: dict, fl: Fleet) -> dict:
    sg = signals(alert, fl)
    sc = sum(x["weight"] for x in sg)
    return {"id": alert["id"], "score": sc, "verdict": verdict(sc), "signals": sg}


def cases(fl: Fleet) -> list[dict]:
    scored = {a["id"]: score_alert(a, fl) for a in fl.alerts}
    groups: list[list[dict]] = []
    for a in fl.alerts:
        for g in groups:
            if g[0]["owner"] == a["owner"] and abs(g[-1]["ts"] - a["ts"]) <= 90:
                g.append(a)
                break
        else:
            groups.append([a])
    out = []
    for i, g in enumerate(groups):
        best = max(g, key=lambda a: scored[a["id"]]["score"])
        sc = scored[best["id"]]
        dev = fl.devices[best["device"]]
        out.append({"id": f"CASE-{i + 1:03d}", "alerts": [a["id"] for a in g], "device": dev["id"], "owner": dev["owner"], "dept": dev["dept"],
                    "os": dev["os"], "ts": best["ts"], "score": sc["score"], "verdict": sc["verdict"], "vendor_severity": best["vendor_severity"],
                    "technique": f"{best['technique']} {best['technique_name']}", "process": best["proc"]["name"], "signals": sc["signals"],
                    "idp": best["idp"], "kinds": [a["truth"]["kind"] for a in g], "labels": [a["truth"]["label"] for a in g]})
    rank = {"contain": 0, "investigate": 1, "needs_info": 2, "close": 3}
    out.sort(key=lambda c: (rank[c["verdict"]], -c["score"], c["ts"]))
    return out


def public(c: dict) -> dict:
    return {k: v for k, v in c.items() if k not in ("kinds", "labels")}


def clock(ts: int) -> str:
    return f"{ts // 60:02d}:{ts % 60:02d}"


def fact_text(c: dict) -> str:
    sig = "; ".join(f"{x['why']}" for x in c["signals"]) or "no signals"
    return (f"device {c['device']} ({c['os']}, {c['dept']}) owner {c['owner']}; {c['technique']}; process {c['process']} at {clock(c['ts'])}; "
            f"signals: {sig}; score {c['score']}; verdict {c['verdict'].replace('_', ' ')}")


def template(c: dict) -> str:
    top = [x for x in c["signals"] if x["weight"] > 0] or c["signals"]
    why = ", ".join(x["why"] for x in top[:3]) or "no strong signals"
    return f"{c['process']} on {c['device']} at {clock(c['ts'])} scored {c['score']}: {why}. Verdict: {c['verdict'].replace('_', ' ')}."


def verify(text: str, c: dict) -> dict:
    allowed = set(NUM.findall(fact_text(c)))
    got = NUM.findall(text)
    bad = sorted({n for n in got if n not in allowed})
    return {"numbers_bad": bad, "passed": bool(text) and not bad}


def explain(c: dict, use_model: bool, simulate_bad: bool, visitor: str) -> dict:
    out = {"case": public(c), "facts": fact_text(c), "playbook": PLAYBOOK[c["verdict"]], "note": template(c), "note_source": "template",
           "tier": "none", "verification": None}
    if not use_model:
        return out
    if simulate_bad:
        res = {"text": f"{c['score'] * 9 + 11} hosts are compromised and the owner is an insider.", "tier": "simulated", "model": "simulated wrong answer", "label": ""}
    else:
        res = model.chat("You are a corporate security analyst assistant. Use only the facts given.",
                         f"Case facts: {fact_text(c)}.\nWrite two short sentences for the on-call engineer: what happened and what to do. "
                         "Use the numbers exactly as written.", 70, visitor)
    if res is None:
        out["tier"] = "unconfigured"
    elif res.get("tier") == "error":
        out.update(tier="error", model_error=res["error"])
    else:
        v = verify(res["text"], c)
        out.update(tier=res["tier"], model=res["model"], label=res["label"], model_text=res["text"], verification=v)
        if v["passed"] and res["tier"] != "offline":
            out.update(note=res["text"], note_source="model")
    return out
