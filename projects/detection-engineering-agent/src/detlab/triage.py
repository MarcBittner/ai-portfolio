"""Alert triage from observable facts only (never the answer key), with playbook steps and a checked model summary."""

import re

from detlab import model
from detlab.telemetry import Replay

RISKY_ASN = {"hosting": 2, "vpn": 2, "tor": 3}
BENIGN_ASN = {"corp", "education", "cloud_internal", "cluster_internal"}
PLAYBOOKS = {
    "credential_stuffing": ["Block or rate-limit the source address at the edge.", "Force a password reset for accounts with a success from it.",
                            "Check whether the address belongs to a known corporate or campus gateway before blocking."],
    "service_key_exfil": ["Rotate the project's service_role key now.", "Pull the gateway log for the key and list the tables read.",
                          "Notify the project owner; confirm the source network is not a backup or sync job."],
    "iam_priv_esc": ["Disable the identity's access keys and detach the policy.", "List every action the identity took since the first change.",
                     "Confirm with the infrastructure owner whether a deploy was running."],
    "k8s_secret_theft": ["Revoke the service account token and restart the workload.", "Rotate every secret it read.",
                         "Confirm with the on-call whether a person was debugging that namespace."],
    "signup_abuse": ["Rate-limit sign-ups from the address and hold the new projects for review.", "Pause the free-tier projects it created.",
                     "Check for a known event (workshop, launch) from that network before blocking."],
    "pg_copy_exfil": ["Revoke the role's login and terminate its sessions.", "Identify the destination of the COPY and what table it read.",
                      "Confirm with the database owner whether a backup or migration was scheduled."],
}
NUM = re.compile(r"\d+(?:\.\d+)?")


def facts(alert: dict, rp: Replay, threat: str) -> dict:
    q = ",".join("?" * len(alert["events"]))
    rows = rp.con.execute(f"SELECT asn, role, action, actor, ip FROM events WHERE id IN ({q})", alert["events"]).fetchall()
    asns = sorted({r[0] for r in rows})
    score = max(RISKY_ASN.get(a, 0) for a in asns) + (1 if alert["bytes"] > 50_000_000 else 0) \
        + (1 if alert["count"] >= 20 else 0) - (2 if set(asns) <= BENIGN_ASN else 0)
    priority = "high" if score >= 3 else "medium" if score >= 1 else "low"
    return {"entity": str(alert["entity"]), "events": alert["count"], "distinct_actors": len({r[3] for r in rows}),
            "bytes": alert["bytes"], "network": ", ".join(asns), "roles": ", ".join(sorted({r[1] for r in rows if r[1]})),
            "actions": ", ".join(sorted({r[2] for r in rows})), "priority": priority,
            "threat": threat}


def fact_text(f: dict) -> str:
    return (f"entity {f['entity']}; {f['events']} events; {f['distinct_actors']} distinct accounts; {f['bytes']} bytes; "
            f"network type {f['network']}; actions {f['actions']}; priority {f['priority']}")


def template(f: dict) -> str:
    return (f"{f['events']} events from {f['entity']} on a {f['network']} network touched {f['distinct_actors']} account(s) "
            f"with actions {f['actions']}. Priority {f['priority']}.")


def prompt(f: dict) -> str:
    return (f"Alert facts: {fact_text(f)}.\nWrite two short sentences for the on-call analyst: what happened and "
            "whether it looks risky. Use the numbers exactly as written.")


def verify(text: str, f: dict) -> dict:
    allowed = set(NUM.findall(fact_text(f)))
    got = NUM.findall(text)
    bad = sorted({n for n in got if n not in allowed})
    return {"numbers_ok": sorted({n for n in got if n in allowed}), "numbers_bad": bad, "passed": bool(text) and not bad}


def explain(alert: dict, rp: Replay, threat: str, use_model: bool, simulate_bad: bool, visitor: str) -> dict:
    f = facts(alert, rp, threat)
    out = {"facts": f, "playbook": PLAYBOOKS[threat], "answer": template(f), "answer_source": "template", "tier": "none",
           "verification": None}
    if not use_model:
        return out
    if simulate_bad:
        res = {"text": f"{f['events'] * 7 + 3} events were seen and the account is compromised.", "tier": "simulated",
               "model": "simulated wrong answer", "label": ""}
    else:
        res = model.chat("You are a security analyst assistant. Use only the facts given.", prompt(f), 70, visitor)
    if res is None:
        out["tier"] = "unconfigured"
    elif res.get("tier") == "error":
        out.update(tier="error", model_error=res["error"])
    else:
        v = verify(res["text"], f)
        out.update(tier=res["tier"], model=res["model"], label=res["label"], model_text=res["text"], verification=v)
        if v["passed"] and res["tier"] != "offline":
            out.update(answer=res["text"], answer_source="model")
    return out
