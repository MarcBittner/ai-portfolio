import math

# Made up for the demo: not any vendor's price list, speed or limit.
MODELS = {
    "openai": {"small": {"in": 0.20, "out": 0.80, "tok_s": 140}, "large": {"in": 2.50, "out": 10.0, "tok_s": 60}},
    "claude": {"small": {"in": 1.00, "out": 5.0, "tok_s": 120}, "large": {"in": 4.00, "out": 20.0, "tok_s": 55}},
}
DIRECTORY = {
    "tax-automation": {"group": "sg-ai-tax-automation", "members": ["r.okafor", "m.lind", "s.devi"]},
    "audit-analytics": {"group": "sg-ai-audit-analytics", "members": ["j.moreau", "k.tan"]},
    "advisory-labs": {"group": None, "members": ["p.ruiz", "a.kohl"]},
}
DATA = {"public": "Public", "internal": "Internal", "confidential": "Client confidential"}
STORES = {"vault": "Secrets vault", "env-file": ".env file", "code": "In the code"}
SAMPLES = {
    "first": {"label": "A first request, with faults", "request": {
        "team": "advisory-labs", "provider": "claude", "tier": "large", "env": "dev", "data": "confidential",
        "peak_rpm": 120, "calls_per_day": 4000, "input_tokens": 3000, "output_tokens": 600, "budget_usd": 500,
        "owner": "p.ruiz", "backup": "", "store": "code", "redaction": False}},
    "prod": {"label": "A production service", "request": {
        "team": "tax-automation", "provider": "openai", "tier": "small", "env": "prod", "data": "confidential",
        "peak_rpm": 300, "calls_per_day": 20000, "input_tokens": 1800, "output_tokens": 300, "budget_usd": 600,
        "owner": "r.okafor", "backup": "m.lind", "store": "vault", "redaction": True}},
}


def cost(q, tier=None):
    m = MODELS[q["provider"]][tier or q["tier"]]
    calls = q["calls_per_day"] * 30
    usd = calls * (q["input_tokens"] * m["in"] + q["output_tokens"] * m["out"]) / 1e6
    return {"tier": tier or q["tier"], "usd_month": round(usd, 2),
            "million_tokens_month": round(calls * (q["input_tokens"] + q["output_tokens"]) / 1e6, 1),
            "seconds_per_answer": round(0.6 + q["output_tokens"] / m["tok_s"], 1)}


def limits(q):
    rpm = math.ceil(q["peak_rpm"] * 1.25 / 10) * 10
    return {"requests_per_min": rpm, "tokens_per_min": rpm * (q["input_tokens"] + q["output_tokens"]),
            "spend_cap_usd": q["budget_usd"], "alert_at_usd": round(q["budget_usd"] * 0.8)}


def checks(q):
    team = DIRECTORY[q["team"]]
    need = math.ceil(cost(q)["usd_month"] * 1.2)

    def c(cid, title, ok, found, fix):
        return {"id": cid, "title": title, "ok": ok, "found": found, "fix": "" if ok else fix}

    return [
        c("group", "Access comes from a directory group", bool(team["group"]),
          f"Group: {team['group'] or 'none'}",
          "Create the security group and let SCIM push it to the vendor organization. Fix creates it."),
        c("owner", "A named owner in the team", q["owner"] in team["members"],
          f"Owner: {q['owner'] or 'none'}", "Pick an owner who is in the team."),
        c("backup", "Production has a second owner", q["env"] != "prod" or
          (q["backup"] in team["members"] and q["backup"] != q["owner"]),
          f"Backup: {q['backup'] or 'none'}", "Name a second person from the team."),
        c("secret", "The key lives in a secrets store", q["store"] == "vault" or
          (q["store"] == "env-file" and q["env"] == "dev"),
          f"Stored: {STORES[q['store']]}", "Keep it in the vault. A .env file is allowed in dev only."),
        c("data", "Client data is redacted first", q["data"] != "confidential" or q["redaction"],
          f"{DATA[q['data']]}, redaction {'on' if q['redaction'] else 'off'}",
          "Turn on redaction before anything leaves."),
        c("tier", "Dev work uses the small model", q["env"] == "prod" or q["tier"] == "small",
          f"{q['env']} on the {q['tier']} model", "Start on the small model; ask again with test results."),
        c("budget", "Budget covers the forecast plus 20 %", q["budget_usd"] >= need,
          f"Budget ${q['budget_usd']:,.0f}, forecast plus 20 % ${need:,}",
          f"Raise the budget to ${need:,} or reduce calls or tokens."),
    ]


def fixed(q):
    """The request with every failed rule repaired; `group` is created by the platform, not by the request."""
    f = dict(q)
    members = DIRECTORY[q["team"]]["members"]
    if f["owner"] not in members:
        f["owner"] = members[0]
    if f["env"] == "prod" and (f["backup"] not in members or f["backup"] == f["owner"]):
        f["backup"] = next(m for m in members if m != f["owner"])
    if not (f["store"] == "vault" or (f["store"] == "env-file" and f["env"] == "dev")):
        f["store"] = "vault"
    if f["data"] == "confidential":
        f["redaction"] = True
    if f["env"] == "dev":
        f["tier"] = "small"
    f["budget_usd"] = max(f["budget_usd"], math.ceil(cost(f)["usd_month"] * 1.2))
    return f
