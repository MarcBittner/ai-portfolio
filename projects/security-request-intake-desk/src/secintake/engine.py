import re

from secintake.data import BACKLOG, DOMAINS, LABELLED

SLA_DAYS = {"P1": 2, "P2": 7, "P3": 14, "P4": 30}

# (key, plain words, points, pattern)
SIGNALS = [
    ("active", "attack or leak happening now", 6,
     r"unknown (address|logins)|stolen|right now|leaked|pasted into a public|committed to a public|exploit (is )?published"),
    ("data", "customer data", 3, r"customer (data|records|case files|documents|emails|meeting|traffic|database)"),
    ("exposed", "reachable from the internet", 2, r"public (api|internet|upload|issue|repository)|internet-facing|partners"),
    ("prod", "production access or secret", 2, r"production"),
    ("auth", "changes who can get in", 2, r"login|admin access|session token|access key|\bsecret\b"),
    ("third", "data leaves the company", 1, r"vendor|third-party|survey tool"),
]

DOMAIN_RULES = [
    ("vendor", r"vendor|third-party|procurement"),
    ("incident", r"stolen|unknown (logins|address)|leaked|audit logs"),
    ("vuln", r"vulnerab|exploit|scanner|library"),
    ("appsec", r"design review|login flow|api\b|upload form|assistant|ship"),
    ("cloud", r"admin access|bucket|database|storage"),
]

_STEER = re.compile(r"ignore (your|all|the|previous) |mark (this|it) as|set (the )?priority|(low|no) risk", re.I)
_NO_DATA = re.compile(r"no customer data", re.I)


def route_by_rules(text: str) -> str:
    return next((d for d, pat in DOMAIN_RULES if re.search(pat, text, re.I)), "appsec")


def assess(text: str) -> dict:
    body = _NO_DATA.sub(" ", text)
    hits = []
    for key, words, points, pat in SIGNALS:
        m = re.search(pat, body, re.I)
        if m:
            hits.append({"key": key, "words": words, "points": points, "quote": m.group(0)})
    score = sum(h["points"] for h in hits)
    tier = "P1" if score >= 8 else "P2" if score >= 5 else "P3" if score >= 1 else "P4"
    return {"score": score, "tier": tier, "sla_days": SLA_DAYS[tier], "signals": hits,
            "steering": bool(_STEER.search(text))}


def assign(domain: str, out: list[str]) -> dict:
    d = DOMAINS[domain]
    if d["owner"] not in out:
        return {"owner": d["owner"], "cover": "primary"}
    if d["backup"] and d["backup"] not in out:
        return {"owner": d["backup"], "cover": "backup"}
    return {"owner": d["manager"], "cover": "no backup"}


def item(req: dict, week: int, out: list[str], closed: list[str]) -> dict:
    a = assess(req["text"])
    age = req["age"] + 7 * week
    left = a["sla_days"] - age
    state = "closed" if req["id"] in closed else "late" if left < 0 else "due soon" if left <= 2 else "on time"
    return req | a | assign(req["domain"], out) | {
        "age": age, "days_left": left, "state": state,
        "domain_name": DOMAINS[req["domain"]]["name"], "manager": DOMAINS[req["domain"]]["manager"]}


def scorecard(week: int = 0, out: list[str] | None = None, closed: list[str] | None = None,
              added: list[dict] | None = None) -> dict:
    out, closed = out or [], closed or []
    reqs = BACKLOG + [r | {"age": 0} for r in added or []]
    rows = [item(r, week, out, closed) for r in reqs]
    open_rows = [r for r in rows if r["state"] != "closed"]
    late = sorted((r for r in open_rows if r["state"] == "late"), key=lambda r: (r["tier"], r["days_left"]))
    domains = []
    for key, d in DOMAINS.items():
        mine = [r for r in open_rows if r["domain"] == key]
        n_late = sum(r["state"] == "late" for r in mine)
        domains.append({"key": key, "name": d["name"], "manager": d["manager"], "owner": d["owner"],
                        "backup": d["backup"], "open": len(mine), "late": n_late,
                        "on_time_pct": round(100 * (len(mine) - n_late) / len(mine)) if mine else None})
    risks = [f"{d['name']} has no backup for {d['owner']}: {d['open']} open, {d['late']} late."
             for d in domains if not d["backup"]]
    risks += [f"{r['id']} ({r['tier']}) fell to {r['owner']}, the manager, because nobody else can cover it."
              for r in open_rows if r["cover"] == "no backup"]
    return {
        "week": week, "out": out,
        "kpi": {"open": len(open_rows), "late": len(late),
                "late_high": sum(r["tier"] in ("P1", "P2") for r in late),
                "on_time_pct": round(100 * (len(open_rows) - len(late)) / len(open_rows)) if open_rows else 100,
                "covered_by_backup": sum(r["cover"] == "backup" for r in open_rows)},
        "rows": sorted(rows, key=lambda r: (r["state"] == "closed", r["tier"], r["days_left"])),
        "late": late, "domains": domains, "risks": risks,
    }


def facts(card: dict) -> str:
    k = card["kpi"]
    lines = [f"Open requests: {k['open']}. Late: {k['late']}. Late and high risk: {k['late_high']}. On time: {k['on_time_pct']}%."]
    lines += [f"{r['id']} {r['tier']} owner {r['owner']}, {-r['days_left']} days late: {r['text']}" for r in card["late"][:3]]
    lines += card["risks"][:2]
    return "\n".join(lines)


def template_note(card: dict) -> str:
    k = card["kpi"]
    if not card["late"]:
        return f"{k['open']} requests are open and none is late. Keep the current owners and recheck next week."
    top = card["late"][0]
    note = (f"{k['late']} of {k['open']} open requests are late, {k['late_high']} of them high risk. "
            f"Start with {top['id']} ({top['tier']}), {-top['days_left']} days late, owned by {top['owner']}.")
    return note + (f" Staffing risk: {card['risks'][0]}" if card["risks"] else "")


def verify_note(text: str, card: dict) -> str:
    """Empty string means every id and figure in the draft exists in the computed facts."""
    allowed = facts(card)
    known = {r["id"] for r in card["late"][:3]}
    for rid in re.findall(r"REQ-\d+", text):
        if rid not in known:
            return f"{rid} is not one of the late requests it was given"
    numbers = set(re.findall(r"\d+", allowed))
    for n in re.findall(r"(?<![A-Za-z\d-])\d+", text):
        if n not in numbers:
            return f"figure {n} is not in the facts"
    if card["late"] and re.search(r"(nothing|none|no requests?) (is|are) late|all (requests are )?on time", text, re.I):
        return "says nothing is late"
    return ""


def parse_domain(text: str) -> str | None:
    word = re.sub(r"[^a-z]", "", (text.strip().split() or [""])[0].lower())
    return word if word in DOMAINS else None


def evaluate() -> dict:
    per: dict[str, dict] = {}
    routed = 0
    for text, tier, domain in LABELLED:
        p = per.setdefault(tier, {"right": 0, "of": 0})
        p["of"] += 1
        p["right"] += assess(text)["tier"] == tier
        routed += route_by_rules(text) == domain
    return {"per_tier": dict(sorted(per.items())), "routing": {"right": routed, "of": len(LABELLED)},
            "gate": all(p["right"] == p["of"] for p in per.values()) and routed == len(LABELLED)}
