LAYERS = {"network": "Network", "endpoint": "Server and device", "identity": "Identity", "application": "Application", "data": "Data", "cloud": "Cloud or hosting"}
STATES = ("none", "partial", "in place")
FLOWS = {"stores": "keeps card numbers", "passes": "card numbers pass through its servers", "hosted": "card entry is on the payment provider's page", "none": "no card payments"}
WEIGHT = {"card data": 3, "payroll": 2, "citizen records": 2}
AGE_FACTOR = {"current": 1, "aging": 2, "legacy": 4}
CAPABILITY = {
    "network": ("Separate the network, deny by default", 2.0),
    "endpoint": ("Detection agent on servers and admin devices", 0.5),
    "identity": ("Single sign-on and MFA for every admin", 0.5),
    "application": ("Web firewall and dependency scanning", 1.0),
    "data": ("Encryption and key rotation", 1.0),
    "cloud": ("Least-privilege roles and posture checks", 1.0),
}

# id, name, built, age, region, origin, card flow, shares network or sign-in with a card system, other data, internet facing, control state per layer in LAYERS order
_ROWS = [
    ("pay", "Online bill payment portal", 2019, "current", "US", "built here", "passes", False, ["citizen records"], True, "1 1 2 1 2 1"),
    ("cash", "Counter cash receipting", 2011, "aging", "US", "acquired", "stores", False, ["citizen records"], False, "1 1 0 0 1 1"),
    ("util", "Utility billing, desktop edition", 2004, "legacy", "US", "built here", "none", True, ["citizen records"], False, "0 0 0 0 1 0"),
    ("erp", "Cloud finance and ledger", 2022, "current", "US", "built here", "hosted", False, ["citizen records"], True, "2 2 2 1 2 1"),
    ("payroll", "Cloud payroll and HR", 2021, "current", "US", "built here", "none", False, ["payroll", "citizen records"], True, "2 2 1 1 2 1"),
    ("oldpay", "Hosted payroll, earlier product", 2009, "legacy", "US", "acquired", "none", False, ["payroll"], True, "1 0 0 0 1 0"),
    ("tax", "Property tax collection", 2015, "aging", "US", "acquired", "hosted", False, ["citizen records"], True, "1 1 1 0 1 1"),
    ("permit", "Permits and licensing", 2024, "current", "US", "built here", "hosted", False, ["citizen records"], True, "2 1 2 1 1 1"),
    ("au", "Staff records, Australia", 2016, "aging", "AU", "acquired", "none", False, ["payroll"], True, "1 1 1 1 1 0"),
    ("nz", "Rates payments, New Zealand", 2013, "aging", "NZ", "acquired", "passes", False, ["citizen records"], True, "1 0 1 0 1 1"),
    ("print", "Bill print and mail", 2008, "legacy", "US", "acquired", "none", True, ["citizen records"], False, "0 1 0 0 0 0"),
    ("bi", "Reporting and analytics", 2023, "current", "US", "built here", "none", False, ["citizen records"], True, "2 2 1 1 1 0"),
]
_KEYS = ("id", "name", "built", "age", "region", "origin", "flow", "connected", "data", "internet")
STACKS = {r[0]: dict(zip(_KEYS, r[:10], strict=True), controls=dict(zip(LAYERS, map(int, r[10].split()), strict=True))) for r in _ROWS}
# A control that cannot be installed on the platform as it is.
BLOCKED = {("util", "endpoint"): "the billing server runs an operating system the agent no longer supports",
           ("oldpay", "identity"): "its own login screen cannot use single sign-on"}


def scope(flow, connected):
    if flow == "stores":
        return "in", "In scope. It keeps card numbers, so the full requirements apply to it and everything around it."
    if flow == "passes":
        return "in", "In scope. Card numbers pass through its servers even though it does not keep them."
    if flow == "hosted":
        return "reduced", "Reduced scope. The provider takes the card, but the page that sends the customer there must still be protected."
    if connected:
        return "in", "In scope as connected. It takes no cards, but shares a network or sign-in with a system that does."
    return "out", "Out of scope, as long as the separation from card systems is tested."


def sensitivity(flow, data):
    return sum(WEIGHT[d] for d in data) + (WEIGHT["card data"] if flow in ("stores", "passes") else 0)


def risk(stack, flow, controls):
    gap = sum(2 - v for v in controls.values())
    return round(sensitivity(flow, stack["data"]) * gap * (1.5 if stack["internet"] else 1))


def state(weeks, fixes=(), controls=()):
    """fixes: (stack, "hosted" | "separate"); controls: (stack, layer, 0..2)."""
    now = {k: {"flow": s["flow"], "connected": s["connected"], "controls": dict(s["controls"])} for k, s in STACKS.items()}
    notes = []
    for sid, fix in fixes:
        cur = now[sid]
        if fix == "hosted" and cur["flow"] in ("stores", "passes"):
            if cur["flow"] == "stores":
                notes.append(f"{STACKS[sid]['name']}: moving card entry out does not remove card numbers already kept. Purge them and keep the proof.")
            cur["flow"] = "hosted"
        elif fix == "separate":
            cur["connected"] = False
    for sid, layer, value in controls:
        now[sid]["controls"][layer] = value

    total = sum(risk(s, now[k]["flow"], now[k]["controls"]) for k, s in STACKS.items())
    candidates, blocked = [], []
    for sid, stack in STACKS.items():
        cur = now[sid]
        for layer, value in cur["controls"].items():
            if value == 2:
                continue
            if (sid, layer) in BLOCKED:
                blocked.append({"stack": stack["name"], "layer": LAYERS[layer], "why": BLOCKED[sid, layer]})
                continue
            cost = CAPABILITY[layer][1] * AGE_FACTOR[stack["age"]] * (2 - value) / 2
            gain = risk(stack, cur["flow"], cur["controls"]) - risk(stack, cur["flow"], {**cur["controls"], layer: 2})
            candidates.append({"stack": stack["name"], "id": sid, "layer": LAYERS[layer], "work": CAPABILITY[layer][0], "weeks": cost, "removes": gain})
    plan, used = [], 0.0
    for c in sorted(candidates, key=lambda c: (-c["removes"] / c["weeks"], c["weeks"], c["id"])):
        if used + c["weeks"] <= weeks:
            plan.append(c)
            used += c["weeks"]
    removed = sum(c["removes"] for c in plan)

    stacks = []
    for sid, stack in STACKS.items():
        cur = now[sid]
        status, why = scope(cur["flow"], cur["connected"])
        stacks.append({**stack, **cur, "flow_text": FLOWS[cur["flow"]], "scope": status, "why": why, "risk": risk(stack, cur["flow"], cur["controls"]),
                       "can_host": cur["flow"] in ("stores", "passes"), "can_separate": cur["flow"] == "none" and cur["connected"]})
    stacks.sort(key=lambda s: -s["risk"])

    in_scope = sum(s["scope"] == "in" for s in stacks)
    reduced = sum(s["scope"] == "reduced" for s in stacks)
    top = ", ".join(s["name"] for s in stacks[:3])
    brief = [
        f"We run {len(STACKS)} software stacks. The three carrying most of the risk are: {top}.",
        f"Card rules apply in full to {in_scope} stacks and in reduced form to {reduced}.",
        f"With {weeks} engineer-weeks this quarter we can do {len(plan)} pieces of work and remove {round(100 * removed / total) if total else 0}% of the open risk score.",
        f"{len(blocked)} gap(s) cannot be closed on the current platform. Each needs an owner to choose: a substitute control, or a retirement date.",
    ]
    return {"stacks": stacks, "plan": plan, "blocked": blocked, "notes": notes, "brief": brief,
            "totals": {"risk": total, "after": total - removed, "weeks_used": round(used, 2), "in_scope": in_scope, "reduced": reduced}}
