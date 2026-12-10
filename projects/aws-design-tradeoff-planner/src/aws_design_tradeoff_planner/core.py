"""Requirements in, two AWS designs out. Every decision here is plain code; a model only reads and rephrases."""
import json
import math
import re

HOURS = 730
SECONDS = HOURS * 3600

FIELDS = {
    "peak_rps": ("Peak requests per second", 200),
    "data_gb": ("Data stored (GB)", 200),
    "availability": ("Availability target (%)", 99.9),
    "rto_min": ("Longest outage allowed (minutes)", 240),
    "rpo_min": ("Most data loss allowed (minutes)", 60),
    "budget_usd": ("Monthly budget (USD)", 10000),
    "engineers": ("Engineers who can run it", 3),
    "region_survival": ("Must survive losing a whole region", False),
    "compliance": ("Compliance", []),
}

SAMPLES = [
    {"id": "support", "title": "Customer support platform",
     "brief": "We run chat support for large retailers. Peak is 900 requests per second and we hold 800 GB. "
              "Our contracts promise 99.99% uptime. We must survive losing a whole AWS region, be back within 15 minutes "
              "and lose no more than 1 minute of data. We need SOC 2. Budget is $20,000 a month and 6 engineers will run it."},
    {"id": "startup", "title": "Small team, new product",
     "brief": "Greenfield booking app. About 40 requests per second at peak, 20 GB of data. 99.9% is fine. "
              "We can be down for 2 hours and lose 15 minutes of data. Budget $1,500 a month, 2 engineers."},
    {"id": "unsound", "title": "A request to push back on",
     "brief": "Payments service, 1500 requests per second, 2000 GB. We need 99.999% uptime, must survive a region outage, "
              "recover in 1 minute with zero data loss, and we need PCI. Budget is $3,000 a month and we have 2 engineers."},
]

_NUM = r"(\d[\d,]*(?:\.\d+)?)"
_DUR = _NUM + r"\s*(second|minute|min|hour|day)s?"
_PATTERNS = {
    "peak_rps": _NUM + r"\s*(?:requests?\s*(?:per|a|/)\s*sec(?:ond)?|rps|req/s)",
    "data_gb": _NUM + r"\s*(gb|tb)\b",
    "availability": r"(\d{2}(?:\.\d+)?)\s*%",
    "budget_usd": r"\$\s*" + _NUM + r"\s*(k\b)?",
    "engineers": _NUM + r"\s*(?:platform\s+|devops\s+)?engineers?",
}
_RTO = [r"(?:back|recover(?:ed|y)?|restored?)\s+(?:with)?in\s+" + _DUR, r"be down for\s+(?:up to\s+)?" + _DUR,
        r"rto\s*(?:of|is|:)?\s*" + _DUR]
_RPO = [r"los(?:e|ing)\s+(?:no more than\s+|at most\s+|up to\s+)?" + _DUR, r"rpo\s*(?:of|is|:)?\s*" + _DUR]
_COMPLIANCE = {"SOC 2": r"soc\s*2", "PCI": r"\bpci\b", "HIPAA": r"\bhipaa\b"}


def _number(s: str) -> float:
    n = float(s.replace(",", ""))
    return int(n) if n.is_integer() else n


def _minutes(value: str, unit: str) -> float:
    n = _number(value) * {"second": 1 / 60, "minute": 1, "min": 1, "hour": 60, "day": 1440}[unit]
    return int(n) if float(n).is_integer() else round(n, 2)


def parse_brief(text: str) -> dict:
    """Return only what the text states."""
    t = text.lower()
    out: dict = {}
    for key, pat in _PATTERNS.items():
        m = re.search(pat, t)
        if not m:
            continue
        v = _number(m.group(1))
        if key == "data_gb" and m.group(2) == "tb":
            v *= 1000
        if key == "budget_usd" and m.group(2):
            v *= 1000
        out[key] = v
    for key, pats in (("rto_min", _RTO), ("rpo_min", _RPO)):
        for pat in pats:
            m = re.search(pat, t)
            if m:
                out[key] = _minutes(m.group(1), m.group(2))
                break
    if re.search(r"(zero|no) data loss", t):
        out["rpo_min"] = 0
    if re.search(r"(surviv\w*|withstand\w*|tolerat\w*)[^.]{0,40}\bregion|region (outage|failure|loss)", t) and not re.search(
            r"(no need|not need|don't need)[^.]{0,40}region", t):
        out["region_survival"] = True
    found = [name for name, pat in _COMPLIANCE.items() if re.search(pat, t)]
    if found:
        out["compliance"] = found
    return out


def merge(stated: dict, model: dict | None = None, brief: str = "") -> tuple[dict, dict]:
    """Fill the requirements. A model value is kept only if its number is written in the brief."""
    req, source = {}, {}
    written = {_number(n) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", brief)}
    for key, (_, default) in FIELDS.items():
        if key in stated:
            req[key], source[key] = stated[key], "stated"
            continue
        v = (model or {}).get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and key not in ("region_survival", "compliance") and v in written:
            req[key], source[key] = v, "model"
        else:
            req[key], source[key] = default, "assumed"
    return req, source


DESIGNS = {
    "serverless": {
        "name": "Serverless, one region",
        "stack": ["API Gateway", "Lambda across 3 zones", "DynamoDB with point-in-time recovery", "CloudWatch alarms"],
        "availability": 99.95, "engineers": 1, "az_rto": 1, "az_rpo": 0, "region_rto": 480, "region_rpo": 60,
        "gives_up": "Cold starts, per-request pricing that climbs with traffic, and no standby if the region fails.",
    },
    "containers": {
        "name": "Containers, one region, 3 zones",
        "stack": ["Load balancer", "ECS on Fargate across 3 zones", "Aurora PostgreSQL with a replica in a second zone",
                  "Backups copied to a second region"],
        "availability": 99.95, "engineers": 2, "az_rto": 2, "az_rpo": 0, "region_rto": 240, "region_rpo": 60,
        "gives_up": "A region outage means rebuilding from backups: hours of downtime.",
    },
    "warm_standby": {
        "name": "Two regions, warm standby",
        "stack": ["Route 53 failover", "ECS in the main region, a small copy in the second",
                  "Aurora Global Database", "Terraform stacks per region", "Scheduled failover drills"],
        "availability": 99.99, "engineers": 4, "az_rto": 2, "az_rpo": 0, "region_rto": 15, "region_rpo": 1,
        "gives_up": "Pays for idle capacity, and failover only works if it is drilled.",
    },
    "active_active": {
        "name": "Two regions, both live",
        "stack": ["Route 53 latency routing", "EKS clusters serving in both regions", "DynamoDB global tables",
                  "Cell-based deploys, one region at a time"],
        "availability": 99.995, "engineers": 6, "az_rto": 1, "az_rpo": 0, "region_rto": 1, "region_rpo": 0.02,
        "gives_up": "Write conflicts become the application's problem, and every release is a two-region release.",
    },
}


def cost(design: str, req: dict) -> list[dict]:
    """Monthly line items from rough list prices; average traffic is taken as a quarter of peak."""
    rps, gb = req["peak_rps"], req["data_gb"]
    millions = rps / 4 * SECONDS / 1e6
    tasks = max(3, math.ceil(rps / 120))
    compute = tasks * HOURS * 0.0494
    db_nodes = max(1, math.ceil(rps / 1500))
    aurora = db_nodes * HOURS * 0.26
    if design == "serverless":
        items = [("API Gateway", millions * 1.00), ("Lambda", millions * 1.03),
                 ("DynamoDB requests", millions * 0.75), ("DynamoDB storage and recovery", gb * 0.45),
                 ("Logs and alarms", 40 + millions * 0.25)]
    elif design == "containers":
        items = [("Load balancer and NAT in 3 zones", 125 + rps * 0.15), (f"Fargate, {tasks} tasks", compute),
                 ("Aurora, writer and replica", aurora * 2), ("Storage and cross-region backups", gb * 0.17),
                 ("Logs, metrics, alarms", 60 + rps * 0.3)]
    elif design == "warm_standby":
        items = [("Load balancers and NAT, 2 regions", 250 + rps * 0.18), (f"Fargate, {tasks} tasks plus 30% standby", compute * 1.3),
                 ("Aurora Global, 2 regions", aurora * 3.4), ("Storage and replication", gb * 0.34),
                 ("Logs, metrics, alarms, drills", 220 + rps * 0.4)]
    else:
        items = [("Load balancers and NAT, 2 regions", 280 + rps * 0.2), ("EKS control planes and nodes, 2 regions", 146 + compute * 2),
                 ("DynamoDB global tables", millions * 2.2), ("Storage in 2 regions", gb * 0.55),
                 ("Cross-region traffic and observability", 400 + rps * 0.9)]
    if "PCI" in req["compliance"]:
        items.append(("PCI: WAF, GuardDuty, Inspector, separate account", 350 + rps * 0.2))
    if "HIPAA" in req["compliance"]:
        items.append(("HIPAA: KMS keys, audit log retention", 150))
    if "SOC 2" in req["compliance"]:
        items.append(("SOC 2: Config, CloudTrail, GuardDuty", 120))
    return [{"item": n, "usd": round(v)} for n, v in items]


def checks(design: str, req: dict, total: int) -> list[dict]:
    d = DESIGNS[design]
    region = req["region_survival"]
    scope = "losing a region" if region else "losing a zone"
    rto = d["region_rto"] if region else d["az_rto"]
    rpo = d["region_rpo"] if region else d["az_rpo"]
    return [
        {"check": "availability", "ok": d["availability"] >= req["availability"],
         "detail": f"plans for {d['availability']}%, target {req['availability']}%"},
        {"check": "outage length", "ok": rto <= req["rto_min"], "detail": f"{scope}: back in {rto} min, limit {req['rto_min']} min"},
        {"check": "data loss", "ok": rpo <= req["rpo_min"], "detail": f"{scope}: lose up to {rpo} min, limit {req['rpo_min']} min"},
        {"check": "region survival", "ok": not region or d["region_rto"] <= 15,
         "detail": "required, standby or second live region" if region else "not required"},
        {"check": "budget", "ok": total <= req["budget_usd"], "detail": f"${total:,} a month against ${req['budget_usd']:,}"},
        {"check": "team size", "ok": d["engineers"] <= req["engineers"],
         "detail": f"engineers needed: about {d['engineers']}, you have {req['engineers']}"},
    ]


def failure_modes(design: str) -> list[dict]:
    d = DESIGNS[design]
    two = design in ("warm_standby", "active_active")
    return [
        {"event": "One server or function crashes", "effect": "Replaced automatically, users do not notice",
         "outage_min": 0, "loss_min": 0},
        {"event": "A whole zone goes down", "effect": "Traffic moves to the other zones", "outage_min": d["az_rto"], "loss_min": d["az_rpo"]},
        {"event": "A whole region goes down",
         "effect": ("The second region takes all traffic" if design == "active_active"
                    else "Fail over to the standby region" if two else "Down until rebuilt from copies in another region"),
         "outage_min": d["region_rto"], "loss_min": d["region_rpo"]},
        {"event": "A bad release", "effect": "Automatic rollback when error alarms fire" + (", second region not yet touched" if two else ""),
         "outage_min": 1 if design == "active_active" else 5, "loss_min": 0},
        {"event": "Someone deletes data", "effect": "Restore to a point in time; replicas copy the delete, so they do not help",
         "outage_min": 60, "loss_min": 5},
    ]


def build(design: str, req: dict) -> dict:
    items = cost(design, req)
    total = sum(i["usd"] for i in items)
    ch = checks(design, req, total)
    return {"id": design, **{k: DESIGNS[design][k] for k in ("name", "stack", "gives_up")}, "cost": items,
            "monthly_usd": total, "checks": ch, "failed": [c["check"] for c in ch if not c["ok"]],
            "failure_modes": failure_modes(design)}


def plan(req: dict) -> dict:
    """Recommend the cheapest design that passes every check; otherwise say which ask has to move."""
    all_ = sorted((build(d, req) for d in DESIGNS), key=lambda x: x["monthly_usd"])
    passing = [d for d in all_ if not d["failed"]]
    pushback: list[str] = []
    if passing:
        pick = passing[0]
        others = [d for d in all_ if d["id"] != pick["id"]]
        rest = passing[1:]
        cheaper = [d for d in others if d["monthly_usd"] < pick["monthly_usd"]]
        other = (min(cheaper, key=lambda d: (len(d["failed"]), d["monthly_usd"])) if cheaper
                 else (rest[0] if rest else others[0]))
        verdict = "recommend"
    else:
        technical = [d for d in all_ if not set(d["failed"]) - {"budget", "team size"}]
        verdict = "push back"
        if technical:
            pick = technical[0]
            if pick["monthly_usd"] > req["budget_usd"]:
                pushback.append(f"The cheapest design that meets the uptime and recovery asks costs ${pick['monthly_usd']:,} a month, "
                                f"not ${req['budget_usd']:,}.")
            if DESIGNS[pick["id"]]["engineers"] > req["engineers"]:
                pushback.append(f"It takes about {DESIGNS[pick['id']]['engineers']} engineers to run. You have {req['engineers']}.")
        else:
            pick = min(all_, key=lambda d: (len(set(d["failed"]) - {"budget", "team size"}), d["monthly_usd"]))
            missed = ", ".join(c for c in pick["failed"] if c not in ("budget", "team size"))
            pushback.append(f"None of these designs meets the ask on: {missed}. That target needs to be renegotiated, "
                            "or priced as custom engineering.")
            pushback.append(f"Even the closest design, \"{pick['name']}\", costs ${pick['monthly_usd']:,} a month and takes about "
                            f"{DESIGNS[pick['id']]['engineers']} engineers, against ${req['budget_usd']:,} and {req['engineers']}.")
        affordable = [d for d in all_ if not {"budget", "team size"} & set(d["failed"]) and d["id"] != pick["id"]]
        other = min(affordable, key=lambda d: len(d["failed"])) if affordable else next(d for d in all_ if d["id"] != pick["id"])
        if affordable:
            pushback.append(f"Within budget and team you can have \"{other['name']}\", which misses: {', '.join(other['failed'])}.")
        else:
            pushback.append("No design here fits both the budget and the team. Raise one of them or lower the targets.")
    a, b = pick, other
    diff = a["monthly_usd"] - b["monthly_usd"]
    ra, rb = DESIGNS[a["id"]]["region_rto"], DESIGNS[b["id"]]["region_rto"]
    trade = (f"\"{a['name']}\" costs ${abs(diff):,} a month {'more' if diff >= 0 else 'less'} than \"{b['name']}\". "
             f"If a region fails, \"{a['name']}\" is back in {ra} min and \"{b['name']}\" in {rb} min, "
             f"so \"{(a if ra <= rb else b)['name']}\" recovers sooner.")
    return {"verdict": verdict, "designs": [a, b], "pushback": pushback, "trade_off": trade}


SYSTEM = ("You brief a non-technical executive. Use only the facts given. Two short sentences, plain words, "
          "no new numbers, no lists.")
EXTRACT_SYSTEM = ("Extract requirements from the text as one JSON object with any of these keys: "
                  + ", ".join(k for k in FIELDS if k not in ("region_survival", "compliance"))
                  + ". Numbers only. Omit what the text does not state. JSON only.")


def facts(result: dict) -> str:
    a = result["designs"][0]
    lead = "Recommended" if result["verdict"] == "recommend" else "Closest to the ask, but not possible as stated"
    return f"{lead}: {a['name']}, ${a['monthly_usd']:,} a month. {result['trade_off']} {' '.join(result['pushback'])}".strip()


def verify_numbers(text: str, source: str) -> list[str]:
    """Numbers in the model's text that are not in the facts it was given."""
    def nums(s: str) -> set:
        return {_number(n) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}

    return sorted(str(n) for n in nums(text) - nums(source))


def parse_model_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return {}
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}
