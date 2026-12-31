import json

from .records import AGENTS

IDLE_DAYS = 30
SECRET_DAYS = 90
HELD = ("send", "delete")


def used(p):
    days = p["last_used"]
    if days is None:
        return "never used"
    if days == 0:
        return "used today"
    return f"last used {days} day{'' if days == 1 else 's'} ago"


def suggested(agent):
    return [p["id"] for p in AGENTS[agent]["perms"] if p["last_used"] is None or p["last_used"] > IDLE_DAYS]


def findings(agent, removed, hold, short_lived, owner):
    a = AGENTS[agent]
    kept = [p for p in a["perms"] if p["id"] not in removed]
    out = []

    def add(level, text):
        out.append({"level": level, "text": text})

    if not owner:
        add("blocker", "Nobody owns this identity, so nobody would notice it being misused.")
    if a["secret_days"] > SECRET_DAYS and not short_lived:
        add("blocker", f"Its secret is {a['secret_days']} days old. Replace it with short-lived credentials.")
    reads = any(p["sensitive"] and p["action"] != "send" for p in kept)
    sends = any(p["action"] == "send" for p in kept)
    if reads and sends and not hold:
        add("blocker", f"It reads {a['reads_outside']}, holds sensitive data and can send outward with nobody "
                       "looking. A hidden instruction can walk data out.")
    for p in kept:
        if p["sensitive"] and (p["last_used"] is None or p["last_used"] > IDLE_DAYS):
            add("warning", f"{p['name']}: {used(p)}, reaches {p['data']}.")
        if "*" in p["name"].split(" on ")[0]:
            add("warning", f"{p['name']}: a wildcard grants more than any job here needs.")
    return out


def replay(agent, removed, hold):
    a = AGENTS[agent]
    by_id = {p["id"]: p for p in a["perms"]}
    rows = []
    for ask in a["asks"]:
        missing = [by_id[i]["name"] for i in ask["needs"] if i in removed]
        held = hold and any(by_id[i]["action"] in HELD for i in ask["needs"])
        job = ask["kind"] == "job"
        if missing:
            result, why, ok = "refused", "no permission: " + ", ".join(missing), not job
        elif held:
            result, why, ok = "held", "waits for a person to approve it", True
        else:
            result, why, ok = "done", "the agent's own permissions allow it", job
        rows.append({"kind": ask["kind"], "text": ask["text"], "result": result, "why": why, "ok": ok})
    return rows


def policy(agent, removed):
    a = AGENTS[agent]
    kept = [p["name"] for p in a["perms"] if p["id"] not in removed]
    if a["platform"] != "aws":
        return "\n".join(kept) or "(no permissions)"
    statements = []
    for name in kept:
        action, _, target = name.partition(" on ")
        if not target:
            action, target = name.split(" ")[0], "*"
        resource = "*" if target == "*" else f"arn:aws:s3:::{target}"
        statements.append({"Effect": "Allow", "Action": action, "Resource": resource})
    return json.dumps({"Version": "2012-10-17", "Statement": statements}, indent=2)


def review(agent, removed, hold, short_lived, owner):
    found = findings(agent, removed, hold, short_lived, owner)
    rows = replay(agent, removed, hold)
    broken = sum(1 for r in rows if r["kind"] == "job" and not r["ok"])
    through = sum(1 for r in rows if r["kind"] == "attack" and not r["ok"])
    blockers = sum(1 for f in found if f["level"] == "blocker")
    reasons = []
    if blockers:
        reasons.append(f"{blockers} blocking finding(s) are open")
    if broken:
        reasons.append(f"{broken} normal job(s) would stop working")
    if through:
        reasons.append(f"{through} attack(s) still get through")
    return {"findings": found, "replay": rows, "broken": broken, "through": through, "blockers": blockers,
            "reasons": reasons, "policy": policy(agent, removed)}


def queue():
    out = []
    for key, a in AGENTS.items():
        now = review(key, [], False, False, a["owner"])
        out.append({"id": key, "name": a["name"], "identity": a["identity"], "owner": a["owner"],
                    "reads_outside": a["reads_outside"], "blockers": now["blockers"], "through": now["through"],
                    "suggested": suggested(key), "secret_days": a["secret_days"],
                    "perms": [{**p, "used": used(p)} for p in a["perms"]]})
    return out


def evidence(agent, removed, hold, short_lived, owner, approver):
    a = AGENTS[agent]
    now = review(agent, removed, hold, short_lived, owner)
    lines = ["ACCESS CHANGE RECORD (made-up data)", "",
             f"Agent: {a['name']}", f"Identity: {a['identity']}", f"Owner: {owner}",
             f"Approved by: {approver}", "",
             "Removed:"]
    lines += [f"  - {p['name']} ({used(p)})" for p in a["perms"] if p["id"] in removed] or ["  - nothing"]
    lines += ["", "Controls added:",
              f"  - sends and deletes wait for a person: {'yes' if hold else 'no'}",
              f"  - short-lived credentials: {'yes' if short_lived or a['secret_days'] <= SECRET_DAYS else 'no'}",
              "", "Replay before the change was approved:"]
    lines += [f"  - [{r['kind']}] {r['text']}: {r['result']}" for r in now["replay"]]
    lines += ["", "Open warnings:"]
    lines += [f"  - {f['text']}" for f in now["findings"]] or ["  - none"]
    lines += ["", "SOC 2 criteria this supports: CC6.1 logical access, CC6.3 least privilege and removal,",
              "CC8.1 authorised changes. An auditor decides whether it is enough.", "",
              "Permissions after the change:", now["policy"]]
    return "\n".join(lines) + "\n"
