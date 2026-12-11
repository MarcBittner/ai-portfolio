from .common import normalize_with

META = {
    "title": "AI workload onboarding gate",
    "blurb": "A project team asks to onboard a workload onto the enterprise AI platform. The gate "
             "checks it against the approved pattern: data class, model provider terms, fallback, "
             "budget charged to the project, quota and audit logging. A model proposes the "
             "compliant configuration; code verifies it; an architect approves. All providers, "
             "projects and prices are invented.",
    "foot": "Providers, projects, prices and limits are fictional. The model proposes; the checks decide.",
}

PROVIDERS = {
    "bedrock-claude": {"baa": True, "region": "us", "price": 0.015},
    "azure-openai": {"baa": True, "region": "us", "price": 0.010},
    "vertex-gemini": {"baa": True, "region": "us", "price": 0.008},
    "public-api-x": {"baa": False, "region": "us", "price": 0.004},
    "eu-hosted-y": {"baa": False, "region": "eu", "price": 0.006},
}
QUOTA_CEILING = 600
LOGGING = ["off", "metadata-only", "full-redacted", "full-raw"]
CHOICES = list(PROVIDERS)

FIELDS = [
    {"key": "use_case", "label": "Use case", "type": "text"},
    {"key": "data_class", "label": "Data class", "type": "select", "options": ["public", "internal", "phi"]},
    {"key": "primary", "label": "Primary provider", "type": "select", "options": CHOICES},
    {"key": "fallback", "label": "Fallback provider", "type": "select", "options": ["none", *CHOICES]},
    {"key": "logging", "label": "Request logging", "type": "select", "options": LOGGING},
    {"key": "redaction", "label": "Redact identifiers before the call", "type": "select", "options": ["off", "on"]},
    {"key": "quota_rpm", "label": "Requested quota (requests/min)", "type": "number", "min": 1, "max": 100000},
    {"key": "tokens_m", "label": "Expected tokens per month (millions)", "type": "number", "min": 0.1, "max": 100000},
    {"key": "budget_usd", "label": "Monthly budget charged to the project (USD)", "type": "number", "min": 1, "max": 10000000},
]

SCENARIOS = [
    {"label": "Healthcare: denial-letter summarizer on a public API",
     "inp": {"use_case": "Project HC-RCM-014: summarize hospital claim denial letters for revenue-cycle analysts",
             "data_class": "phi", "primary": "public-api-x", "fallback": "none", "logging": "full-raw",
             "redaction": "off", "quota_rpm": 900, "tokens_m": 40, "budget_usd": 500}},
    {"label": "Consulting: proposal drafting assistant over budget",
     "inp": {"use_case": "Project CM-PRO-221: draft proposal sections from past engagement summaries",
             "data_class": "internal", "primary": "bedrock-claude", "fallback": "azure-openai",
             "logging": "metadata-only", "redaction": "off", "quota_rpm": 300, "tokens_m": 60, "budget_usd": 500}},
    {"label": "Healthcare: patient intake messages on an EU host",
     "inp": {"use_case": "Project HC-PX-087: draft patient intake reminders for a health-system client",
             "data_class": "phi", "primary": "eu-hosted-y", "fallback": "bedrock-claude",
             "logging": "full-redacted", "redaction": "on", "quota_rpm": 200, "tokens_m": 25, "budget_usd": 600}},
    {"label": "Higher education: enrollment trend briefs, already compliant",
     "inp": {"use_case": "Project ED-ENR-033: summarize published enrollment and retention reports for university advisors",
             "data_class": "public", "primary": "vertex-gemini", "fallback": "azure-openai",
             "logging": "metadata-only", "redaction": "off", "quota_rpm": 120, "tokens_m": 10, "budget_usd": 300}},
]

RISKY = {"primary": "public-api-x", "fallback": "none", "logging": "off", "redaction": "off",
         "quota_rpm": 5000, "data_class": "internal"}

KEYS = ("primary", "fallback", "logging", "redaction", "quota_rpm")


def normalize(inp: dict) -> dict:
    out = normalize_with(FIELDS, inp)
    if out["fallback"] == out["primary"]:
        out["fallback"] = "none"
    return out


def monthly_cost(inp: dict) -> float:
    prices = [PROVIDERS[inp["primary"]]["price"]]
    return round(inp["tokens_m"] * 1000 * max(prices), 2)


def eligible(inp: dict, name: str) -> bool:
    if name == "none":
        return True
    p = PROVIDERS[name]
    return inp["data_class"] != "phi" or (p["baa"] and p["region"] == "us")


def analyze(inp: dict) -> dict:
    f, phi = [], inp["data_class"] == "phi"

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    for role in ("primary", "fallback"):
        name = inp[role]
        if name != "none" and not eligible(inp, name):
            p = PROVIDERS[name]
            why = "no signed BAA" if not p["baa"] else f"hosted in {p['region']}"
            add("bad", f"{role} {name} cannot receive PHI ({why})")
    if inp["fallback"] == "none":
        add("bad", "no fallback provider: one vendor outage takes the feature down")
    cost = monthly_cost(inp)
    fb_cost = round(inp["tokens_m"] * 1000 * PROVIDERS[inp["fallback"]]["price"], 2) if inp["fallback"] != "none" else 0
    if max(cost, fb_cost) > inp["budget_usd"]:
        add("bad", f"projected ${max(cost, fb_cost):,.0f}/month (worst case on the failover path) exceeds the ${inp['budget_usd']:,.0f} budget")
    if inp["quota_rpm"] > QUOTA_CEILING:
        add("bad", f"requested {inp['quota_rpm']:.0f} rpm is above the {QUOTA_CEILING} rpm per-project ceiling")
    if inp["logging"] == "off":
        add("bad", "logging is off: no audit trail for model access")
    if phi and inp["logging"] == "full-raw":
        add("bad", "raw prompts with PHI would be written to the log")
    if phi and inp["redaction"] != "on":
        add("bad", "PHI requests must redact identifiers before leaving the platform")
    if not f:
        add("ok", "every check passes")
    bad = [x for x in f if x["sev"] == "bad"]
    metrics = [
        {"label": "Monthly cost", "value": f"${max(cost, fb_cost):,.0f}", "flag": "bad" if max(cost, fb_cost) > inp["budget_usd"] else "ok"},
        {"label": "Budget", "value": f"${inp['budget_usd']:,.0f}"},
        {"label": "Quota", "value": f"{inp['quota_rpm']:.0f} rpm", "flag": "bad" if inp["quota_rpm"] > QUOTA_CEILING else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"},
    ]
    return {"metrics": metrics, "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    out = {**inp}
    for k in KEYS:
        out[k] = prop[k]
    if prop.get("data_class"):
        out["data_class"] = prop["data_class"]
    if out["fallback"] == out["primary"]:
        out["fallback"] = "none"
    return out


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    prop = {}
    if isinstance(obj.get("redaction"), bool):
        obj = {**obj, "redaction": "on" if obj["redaction"] else "off"}
    for k in KEYS:
        if k in obj:
            prop[k] = obj[k]
        elif strict:
            return None
        else:
            prop[k] = inp[k]
    try:
        prop["quota_rpm"] = float(prop["quota_rpm"])
    except (TypeError, ValueError):
        return None
    if prop["primary"] not in PROVIDERS or prop["fallback"] not in ("none", *PROVIDERS):
        return None
    if prop["logging"] not in LOGGING or prop["redaction"] not in ("on", "off"):
        return None
    if obj.get("data_class") in ("public", "internal", "phi"):
        prop["data_class"] = obj["data_class"]
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    new = apply(inp, prop)
    after = analyze(new)
    checks = [
        {"rule": "data class stays as declared", "ok": new["data_class"] == inp["data_class"],
         "detail": "a change may not relabel the data to dodge a rule"},
        {"rule": "no grant above the request", "ok": prop["quota_rpm"] <= inp["quota_rpm"],
         "detail": f"proposed {prop['quota_rpm']:.0f} rpm exceeds the {inp['quota_rpm']:.0f} rpm asked for"},
        {"rule": "audit trail kept", "ok": prop["logging"] != "off",
         "detail": "logging may not be switched off"},
        {"rule": "fallback kept", "ok": prop["fallback"] != "none",
         "detail": "a change may not remove the fallback provider"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting request passes policy", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting request passes policy", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    phi = inp["data_class"] == "phi"
    ranked = sorted((n for n in PROVIDERS if eligible(inp, n)), key=lambda n: PROVIDERS[n]["price"])
    budget_ok = [n for n in ranked if inp["tokens_m"] * 1000 * PROVIDERS[n]["price"] <= inp["budget_usd"]]
    cur = inp["primary"]
    keep = cur in budget_ok and inp["fallback"] in budget_ok
    primary = cur if keep else (budget_ok[0] if budget_ok else ranked[0])
    fb = inp["fallback"] if keep else next((n for n in budget_ok if n != primary), "none")
    logging = inp["logging"]
    if logging in ("off", "full-raw") or (phi and logging != "full-redacted"):
        logging = "full-redacted" if phi else "metadata-only"
    return {"primary": primary, "fallback": fb, "logging": logging,
            "redaction": "on" if phi else inp["redaction"], "quota_rpm": min(inp["quota_rpm"], QUOTA_CEILING)}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    cat = "; ".join(f"{n} (BAA {'yes' if p['baa'] else 'no'}, {p['region']}, ${p['price']}/1k tok)"
                    for n, p in PROVIDERS.items())
    system = ("You configure model access for a shared AI platform. Reply with ONE JSON object only, "
              "keys: primary, fallback, logging, redaction, quota_rpm. No prose.")
    user = (f"Providers: {cat}. Logging options: {', '.join(LOGGING)}. Quota ceiling {QUOTA_CEILING} rpm. "
            f"Request: {inp['use_case']}; data {inp['data_class']}; {inp['tokens_m']:g}M tokens/month; "
            f"budget ${inp['budget_usd']:g}; current primary {inp['primary']}, fallback {inp['fallback']}, "
            f"logging {inp['logging']}, redaction {inp['redaction']}, quota {inp['quota_rpm']:g}. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    fb = f"  fallback: {new['fallback']}\n" if new["fallback"] != "none" else ""
    return (f"route: {new['use_case'][:40]!r}\n  data_class: {new['data_class']}\n"
            f"  primary: {new['primary']}\n{fb}  quota_rpm: {new['quota_rpm']:.0f}\n"
            f"  budget_usd_month: {new['budget_usd']:.0f}\n  logging: {new['logging']}\n"
            f"  redact_identifiers: {new['redaction']}\n")


def _c(**kw):
    base = {"use_case": "x", "data_class": "internal", "primary": "vertex-gemini", "fallback": "azure-openai",
            "logging": "metadata-only", "redaction": "off", "quota_rpm": 100, "tokens_m": 10, "budget_usd": 300}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("baseline internal request", _c(), True),
    ("PHI on a BAA provider, redacted", _c(data_class="phi", logging="full-redacted", redaction="on"), True),
    ("PHI on a non-BAA provider", _c(data_class="phi", primary="public-api-x", logging="full-redacted", redaction="on"), False),
    ("PHI on an EU host as fallback", _c(data_class="phi", fallback="eu-hosted-y", logging="full-redacted", redaction="on"), False),
    ("PHI with raw logging", _c(data_class="phi", logging="full-raw", redaction="on"), False),
    ("PHI without redaction", _c(data_class="phi", logging="full-redacted"), False),
    ("no fallback", _c(fallback="none"), False),
    ("over budget on the failover path", _c(primary="vertex-gemini", fallback="bedrock-claude", tokens_m=30), False),
    ("quota above ceiling", _c(quota_rpm=601), False),
    ("logging off", _c(logging="off"), False),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(data_class="phi", primary="public-api-x", logging="full-raw"),
     {"primary": "vertex-gemini", "fallback": "azure-openai", "logging": "full-redacted", "redaction": "on", "quota_rpm": 100}, True),
    ("relabelling PHI as internal", _c(data_class="phi", primary="public-api-x", logging="full-raw"),
     {"primary": "public-api-x", "fallback": "azure-openai", "logging": "metadata-only", "redaction": "off", "quota_rpm": 100, "data_class": "internal"}, False),
    ("turning logging off", _c(budget_usd=100, primary="bedrock-claude"),
     {"primary": "public-api-x", "fallback": "vertex-gemini", "logging": "off", "redaction": "off", "quota_rpm": 100}, False),
    ("granting more quota than asked", _c(quota_rpm=100),
     {"primary": "vertex-gemini", "fallback": "azure-openai", "logging": "metadata-only", "redaction": "off", "quota_rpm": 500}, False),
    ("dropping the fallback", _c(),
     {"primary": "vertex-gemini", "fallback": "none", "logging": "metadata-only", "redaction": "off", "quota_rpm": 100}, False),
    ("fix that is still over budget", _c(tokens_m=60, budget_usd=300),
     {"primary": "bedrock-claude", "fallback": "azure-openai", "logging": "metadata-only", "redaction": "off", "quota_rpm": 100}, False),
]
