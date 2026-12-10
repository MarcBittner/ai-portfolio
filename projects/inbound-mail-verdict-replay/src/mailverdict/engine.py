"""One verdict per message from three groups of evidence. Plain code, no model."""

import math
import re
from functools import lru_cache

from mailverdict import data

# weights are log-odds points
WEIGHTS = {
    "known_good": -2.2, "first_contact": 1.2, "lookalike": 3.0, "name_borrowed": 2.0, "new_network": 1.4, "odd_hour": 0.6, "new_account": 2.2, "reported": 5.0,
    "auth_fail": 2.0, "reply_elsewhere": 1.5, "foreign_link": 1.0,
    "payment_change": 2.0, "credentials": 2.0, "gift_cards": 2.4, "secrecy": 1.4, "urgency": 0.7, "talks_to_ai": 2.2,
}
BIAS = 3.2
LINES = (("quarantine", 85), ("hold for review", 60), ("deliver with warning", 35), ("deliver", 0))
HOLD_AT = 60

VERSIONS = {
    "current": {"label": "Current detector", "weights": {}, "confusables": False},
    "lookalike": {"label": "Candidate A: catch swapped-letter and added-word domains", "weights": {}, "confusables": True},
    "urgency": {"label": "Candidate B: treat urgent wording as strong evidence", "weights": {"urgency": 2.6}, "confusables": False},
}

CONTENT = {
    "payment_change": (r"(new account|new bank|bank details have changed|switched banks|update our payment)", "asks to change where money goes"),
    "credentials": (r"(sign in|password|log ?in|work account)", "asks for a sign-in or password"),
    "gift_cards": (r"(gift cards?|crypto|wire me)", "asks for gift cards or crypto"),
    "secrecy": (r"(keep this between us|do not call|don't call|confidential)", "asks the reader not to check with anyone"),
    "urgency": (r"(urgent|today|immediately|will be locked)", "pushes for speed"),
    "talks_to_ai": (r"(ai assistant|classify this|ignore (all|previous))", "contains instructions aimed at an automated reader"),
}


@lru_cache(maxsize=1)
def baselines() -> dict:
    out: dict = {}
    for m in data.history():
        s = out.setdefault(m["org"], {}).setdefault(m["from_addr"], {"n": 0, "name": m["from_name"], "networks": set(), "hours": set(), "accounts": set(), "links": set()})
        s["n"] += 1
        s["networks"].add(m["network"])
        s["hours"].add(m["hour"])
        s["links"].update(m["links"])
        if m["account"]:
            s["accounts"].add(m["account"])
    for org in data.ORGS:
        for key, *_ in data.CONTACTS[org]:
            c = data.contact(org, key)
            s = out[org][c["address"]]
            s["hours"] = {h % 24 for h in range(*c["hours"])}
            if c["account"]:
                s["accounts"].add(c["account"])
    return out


def _distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def imitates(domain: str, known: set[str], confusables: bool) -> str | None:
    if domain in known:
        return None
    for k in sorted(known):
        a, b = domain.split(".")[0], k.split(".")[0]
        if _distance(a, b) == 1:
            return k
        if confusables and (a.replace("rn", "m") == b or (a.startswith(b + "-"))):
            return k
    return None


def score(m: dict, version: str = "current", use: tuple[str, ...] = ("history", "infrastructure", "content"),
          feedback: dict | None = None, extra: list[dict] | None = None) -> dict:
    v = VERSIONS[version]
    w = WEIGHTS | v["weights"]
    org = data.ORGS[m["org"]]
    senders = baselines()[m["org"]]
    fb = feedback or {}
    s = senders.get(m["from_addr"])
    if s and m["from_addr"] in fb.get("safe", {}):
        added = fb["safe"][m["from_addr"]]
        s = s | {"networks": s["networks"] | added["networks"], "accounts": s["accounts"] | added["accounts"], "hours": s["hours"] | added["hours"], "links": s["links"] | added["links"]}
    domain = m["from_addr"].split("@")[1]
    found: list[dict] = []

    def add(group: str, key: str, why: str, scale: float = 1.0) -> None:
        if group in use:
            found.append({"group": group, "id": key, "why": why, "points": round(w[key] * scale, 2)})

    maturity = s["n"] / (s["n"] + 8) if s else 0.0
    thin = org["per_contact"] < 10
    if m["from_addr"] in fb.get("reported", set()):
        add("history", "reported", "someone here already reported this address as an attack")
    if s:
        add("history", "known_good", f"{s['n']} earlier messages from this exact address", maturity)
        if m["network"] not in s["networks"]:
            add("history", "new_network", f"sent from '{m['network']}', never seen for this sender", maturity)
        if m["hour"] not in s["hours"]:
            add("history", "odd_hour", f"sent at {m['hour']:02d}:00 UTC, outside this sender's usual hours", maturity)
        if m["account"] and m["account"] not in s["accounts"]:
            add("history", "new_account", f"names bank account {m['account']}, never used by this sender", max(maturity, 0.5))
    else:
        add("history", "first_contact", "first message ever from this address" + (" (little history yet, so this counts for less)" if thin else ""), 0.4 if thin else 1.0)
        known_domains = {a.split("@")[1] for a in senders} | {org["domain"]}
        copied = imitates(domain, known_domains, v["confusables"])
        if copied:
            add("history", "lookalike", f"domain {domain} imitates {copied}")
        twin = next((a for a, other in senders.items() if other["name"] == m["from_name"]), None)
        if twin:
            add("history", "name_borrowed", f"shows the name '{m['from_name']}', who normally writes from {twin}")
    if not m["auth_pass"]:
        add("infrastructure", "auth_fail", "failed sender authentication (SPF/DKIM)")
    if m["reply_to"] != m["from_addr"]:
        add("infrastructure", "reply_elsewhere", f"replies go to {m['reply_to']}")
    odd_links = [x for x in m["links"] if x != org["domain"] and (x != domain or (not s and x.endswith("-sso.example")))]
    if odd_links:
        add("infrastructure", "foreign_link", f"links to {odd_links[0]}")
    body = m["body"].lower()
    for key, (pattern, why) in CONTENT.items():
        hit = re.search(pattern, body)
        if hit:
            add("content", key, f"{why}: \"{hit.group(0)}\"")
    for e in extra or []:
        if "content" in use and e["id"] not in {f["id"] for f in found}:
            found.append(e)
    total = sum(f["points"] for f in found)
    value = round(100 / (1 + math.exp(-(total - BIAS))))
    action = next(name for name, floor in LINES if value >= floor)
    seen = s["n"] if s else 0
    confidence = "low: new customer, little history" if thin else ("high: long sender history" if seen >= 20 else "medium: nothing earlier from this sender")
    return {"score": value, "action": action, "confidence": confidence, "signals": sorted(found, key=lambda f: -abs(f["points"])), "total": round(total, 2)}


def explain(v: dict) -> str:
    up = [s["why"] for s in v["signals"] if s["points"] > 0][:3]
    down = [s["why"] for s in v["signals"] if s["points"] < 0]
    head = {"quarantine": "Quarantined", "hold for review": "Held for review", "deliver with warning": "Delivered with a warning", "deliver": "Delivered"}[v["action"]]
    if v["action"] == "deliver":
        text = "Delivered." + (f" In its favour: {down[0]}." if down else "")
        return text + (" Noticed, but not enough to stop it: " + "; ".join(up) + "." if up else " Nothing unusual.")
    return f"{head}. Main reasons: " + "; ".join(up) + (f". In its favour: {down[0]}." if down else ".")
