import hashlib

CLIENT = "Larkspur Freight (made up)"

FLAGS = {
    "internet": "reachable from the internet",
    "mfa": "sign-in needs a second factor",
    "authz": "checks who owns each record",
    "validated": "validates input",
    "encrypted": "data encrypted at rest",
    "rate_limit": "limits request rate",
    "logged": "writes an audit log",
    "tools": "model can take actions",
    "approval": "a person approves those actions",
}

COMPONENTS = {
    "portal": {"name": "Customer portal", "data": "shipment and contact records", "value": 4, "calls": ["api", "assistant"],
               "facts": {"internet": True, "mfa": False, "validated": True, "rate_limit": True, "logged": True}},
    "api": {"name": "Shipments API", "data": "shipment records of every customer", "value": 5, "calls": ["db", "payments"],
            "facts": {"internet": True, "authz": False, "validated": True, "rate_limit": False, "logged": True}},
    "assistant": {"name": "Support assistant (LLM)", "data": "customer messages", "value": 4, "calls": ["api"],
                  "facts": {"internet": True, "tools": True, "approval": False, "logged": False}},
    "admin": {"name": "Operations console", "data": "staff functions and refunds", "value": 5, "calls": ["api", "db"],
              "facts": {"internet": False, "mfa": True, "logged": True}},
    "db": {"name": "Orders database", "data": "names, addresses, invoices", "value": 5, "calls": [],
           "facts": {"internet": False, "encrypted": True, "logged": False}},
    "payments": {"name": "Payment connector", "data": "payment tokens", "value": 5, "calls": [],
                 "facts": {"internet": False, "validated": False, "logged": True}},
}

# id, facts that must all hold, likelihood 1-5, title, business effect, fix
RULES = [
    ("account-takeover", {"internet": True, "mfa": False}, 4, "Stolen password opens a customer account",
     "A stranger reads and changes that customer's shipments.", "Require a second factor at sign-in."),
    ("broken-ownership", {"authz": False}, 5, "Changing a record number shows another customer's data",
     "One login can read every customer's shipments.", "Check record ownership on the server for every call."),
    ("flooding", {"internet": True, "rate_limit": False}, 3, "Request flood slows or stops the service",
     "Customers cannot book or track shipments.", "Limit requests per account and per address."),
    ("prompt-injection", {"tools": True, "approval": False}, 4, "A customer message steers the assistant into an action",
     "Refunds or address changes happen that nobody asked for.", "Hold every action for a person to approve."),
    ("plain-storage", {"encrypted": False}, 2, "A copied disk or backup exposes stored data",
     "Names, addresses and invoices become public.", "Encrypt at rest and keep keys apart from the data."),
    ("bad-input", {"validated": False}, 3, "Crafted input reaches a system that trusts it",
     "Wrong amounts are charged or records are corrupted.", "Validate type, range and signature before use."),
    ("no-trail", {"logged": False}, 3, "An incident cannot be reconstructed",
     "Nobody can tell the client what was taken or changed.", "Write an audit log that the component cannot edit."),
]


class Refused(Exception):
    pass


def facts_with(overrides):
    facts = {cid: dict(c["facts"]) for cid, c in COMPONENTS.items()}
    for cid, changed in (overrides or {}).items():
        for flag, value in changed.items():
            if cid in facts and flag in facts[cid]:
                facts[cid][flag] = bool(value)
    return facts


def path_to(target, facts):
    queue = [[c] for c in COMPONENTS if facts[c].get("internet")]
    seen = {p[0] for p in queue}
    while queue:
        path = queue.pop(0)
        if path[-1] == target:
            return [COMPONENTS[c]["name"] for c in path]
        for nxt in COMPONENTS[path[-1]]["calls"]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(path + [nxt])
    return []


def stamp(threat):
    text = "|".join([threat["component"], threat["title"], threat["effect"], threat["fix"], repr(sorted(threat["evidence"].items())), str(threat["score"]), repr(threat["problems"])])
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def scored(tid, cid, evidence, likelihood, title, effect, fix, facts, source, problems=()):
    impact = COMPONENTS[cid]["value"] if cid in COMPONENTS else 0
    path = path_to(cid, facts) if cid in COMPONENTS else []
    t = {"id": tid, "component": cid, "component_name": COMPONENTS.get(cid, {}).get("name", cid), "evidence": evidence,
         "title": title, "effect": effect, "fix": fix, "likelihood": likelihood, "impact": impact,
         "score": likelihood * impact, "path": path, "source": source, "problems": list(problems)}
    t["stamp"] = stamp(t)
    return t


def rule_threats(facts):
    out = []
    for cid in COMPONENTS:
        for rid, need, likelihood, title, effect, fix in RULES:
            if all(facts[cid].get(k) is v for k, v in need.items()):
                out.append(scored(f"{rid}:{cid}", cid, need, likelihood, title, effect, fix, facts, "rule"))
    return out


def check_draft(d, facts, known_titles):
    problems = []
    cid = d.get("component", "")
    evidence = d.get("evidence") or {}
    if cid not in COMPONENTS:
        problems.append(f"Names a component that is not in the inventory: {cid or 'none'}.")
    elif not evidence:
        problems.append("Cites no fact from the inventory.")
    else:
        for flag, value in evidence.items():
            if flag not in facts[cid]:
                problems.append(f"Cites a fact the inventory does not record: {FLAGS.get(flag, flag)}.")
            elif facts[cid][flag] is not value:
                problems.append(f"Contradicts the inventory: \"{FLAGS[flag]}\" is {'yes' if facts[cid][flag] else 'no'}.")
    if not d.get("fix"):
        problems.append("Proposes no fix.")
    if d.get("title", "").strip().lower() in known_titles:
        problems.append("Repeats a threat already on the list.")
    return problems


def evaluate(overrides, drafts, decisions):
    facts = facts_with(overrides)
    threats = rule_threats(facts)
    titles = {t["title"].lower() for t in threats}
    for i, d in enumerate(drafts):
        problems = check_draft(d, facts, titles)
        titles.add(d["title"].strip().lower())
        likelihood = max(1, min(5, int(d.get("likelihood", 3))))
        threats.append(scored(f"ai:{i}", d.get("component", ""), d.get("evidence") or {}, likelihood, d["title"],
                              d.get("effect", ""), d.get("fix", ""), facts, d.get("source", "AI draft"), problems))
    voided = []
    for t in threats:
        dec = decisions.get(t["id"])
        t["status"], t["by"] = ("blocked" if t["problems"] else "waiting"), ""
        if not dec:
            continue
        if dec.get("stamp") != t["stamp"]:
            voided.append(t["id"])
        elif dec.get("verdict") == "reject":
            t["status"], t["by"] = "rejected", dec.get("by", "")
        elif not t["problems"] and dec.get("by", "").strip():
            t["status"], t["by"] = "approved", dec["by"].strip()
    threats.sort(key=lambda t: (-t["score"], t["id"]))
    return {"facts": facts, "threats": threats, "voided": voided, "brief": brief(threats)}


def brief(threats):
    approved = [t for t in threats if t["status"] == "approved"]
    waiting = sum(t["status"] == "waiting" for t in threats)
    lines = [f"Risk brief for {CLIENT}"]
    if not approved:
        lines.append("Nothing has been signed off yet, so there is nothing to send.")
    else:
        lines.append(f"{len(approved)} signed-off risk(s). Fix these first:")
        for n, t in enumerate(approved[:5], 1):
            lines.append(f"{n}. {t['title']} ({t['component_name']}, score {t['score']} of 25). {t['effect']} Fix: {t['fix']} Signed off by {t['by']}.")
        if len(approved) > 5:
            lines.append(f"{len(approved) - 5} lower-scored risk(s) are in the appendix.")
    if waiting:
        lines.append(f"Not yet reviewed: {waiting}. They are left out of this brief.")
    return "\n".join(lines)
