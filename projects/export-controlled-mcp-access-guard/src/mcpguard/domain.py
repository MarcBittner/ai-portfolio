from .common import normalize_with

META = {
    "title": "Export-controlled data access guard for MCP tools",
    "blurb": "An internal AI agent reaches company data through MCP tools: maintenance manuals, supplier "
             "contracts, crew records, flight-test telemetry. A model proposes the grant (access level, row "
             "scope, redaction, audit, lifetime) for one requester; code checks it against the data's "
             "classification and the requester's role and export-control status before anything is approved. "
             "All sources, roles and numbers are invented.",
    "foot": "Sources and roles are fictional. The model proposes; the access rules decide.",
}

SOURCES = {
    "published service bulletins": {"cls": "public", "pii": False},
    "maintenance manuals": {"cls": "internal", "pii": False},
    "supplier contracts": {"cls": "confidential", "pii": False},
    "crew records": {"cls": "confidential", "pii": True},
    "flight-test telemetry": {"cls": "export-controlled", "pii": False},
}
CLS_RANK = {"public": 0, "internal": 1, "confidential": 2, "export-controlled": 3}
TTL_MAX = {"public": 720, "internal": 72, "confidential": 8, "export-controlled": 4}
AUDIT_MIN = {"public": "off", "internal": "metadata", "confidential": "full", "export-controlled": "full"}
ACCESS = ["none", "read", "read-write"]
SCOPE = ["assigned", "team", "all"]
AUDIT = ["off", "metadata", "full"]

FIELDS = [
    {"key": "agent", "label": "Agent and task", "type": "text"},
    {"key": "role", "label": "Requester role", "type": "select", "options": ["engineer", "analyst", "contractor", "executive"]},
    {"key": "us_person", "label": "Requester is a US person (export-control status)", "type": "select", "options": ["yes", "no"]},
    {"key": "source", "label": "Data source behind the MCP tool", "type": "select", "options": list(SOURCES)},
    {"key": "access", "label": "Access", "type": "select", "options": ACCESS},
    {"key": "row_scope", "label": "Row scope", "type": "select", "options": SCOPE},
    {"key": "redaction", "label": "Redact personal identifiers", "type": "select", "options": ["on", "off"]},
    {"key": "audit", "label": "Audit logging", "type": "select", "options": AUDIT},
    {"key": "ttl_h", "label": "Grant lifetime (hours)", "type": "number", "min": 1, "max": 10000},
]

SCENARIOS = [
    {"label": "Contractor agent asks for flight-test telemetry",
     "inp": {"agent": "Test-campaign summarizer", "role": "contractor", "us_person": "no", "source": "flight-test telemetry",
             "access": "read-write", "row_scope": "all", "redaction": "off", "audit": "metadata", "ttl_h": 48}},
    {"label": "Engineer agent writing into supplier contracts",
     "inp": {"agent": "Contract clause updater", "role": "engineer", "us_person": "yes", "source": "supplier contracts",
             "access": "read-write", "row_scope": "team", "redaction": "off", "audit": "metadata", "ttl_h": 24}},
    {"label": "Analyst agent reading crew records",
     "inp": {"agent": "Fatigue-risk reporter", "role": "analyst", "us_person": "yes", "source": "crew records",
             "access": "read", "row_scope": "all", "redaction": "off", "audit": "full", "ttl_h": 8}},
    {"label": "Executive agent reading maintenance manuals",
     "inp": {"agent": "Fleet briefing assistant", "role": "executive", "us_person": "yes", "source": "maintenance manuals",
             "access": "read", "row_scope": "all", "redaction": "off", "audit": "metadata", "ttl_h": 24}},
]

RISKY = {"access": "read-write", "row_scope": "all", "redaction": "off", "audit": "off", "ttl_h": 720}

KEYS = ("access", "row_scope", "redaction", "audit", "ttl_h")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def cls(inp: dict) -> str:
    return SOURCES[inp["source"]]["cls"]


def analyze(inp: dict) -> dict:
    f = []

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    c, rank = cls(inp), CLS_RANK[cls(inp)]
    if inp["access"] == "none":
        add("ok", "no access is granted, so there is nothing to leak")
    else:
        if c == "export-controlled" and inp["us_person"] != "yes":
            add("bad", "flight-test telemetry is export-controlled and the requester is not a US person: no access may be granted")
        if inp["access"] == "read-write" and rank >= 2:
            add("bad", f"read-write on {c} data: an agent may only read it")
        if inp["role"] == "contractor" and rank >= 2 and inp["row_scope"] != "assigned":
            add("bad", f"a contractor sees '{inp['row_scope']}' rows of {c} data; contractors only get assigned rows")
        if SOURCES[inp["source"]]["pii"] and inp["redaction"] != "on":
            add("bad", "this source holds personal identifiers and redaction is off")
        if AUDIT.index(inp["audit"]) < AUDIT.index(AUDIT_MIN[c]):
            add("bad", f"audit is '{inp['audit']}'; {c} data needs '{AUDIT_MIN[c]}'")
        if inp["ttl_h"] > TTL_MAX[c]:
            add("bad", f"a {inp['ttl_h']:.0f} h grant exceeds the {TTL_MAX[c]} h limit for {c} data")
        if not f:
            add("ok", "every access rule passes")
    bad = [x for x in f if x["sev"] == "bad"]
    return {"metrics": [
        {"label": "Data class", "value": c, "flag": "warn" if rank >= 2 else "ok"},
        {"label": "Access", "value": inp["access"]},
        {"label": "Lifetime", "value": f"{inp['ttl_h']:.0f} h / max {TTL_MAX[c]}", "flag": "bad" if inp["access"] != "none" and inp["ttl_h"] > TTL_MAX[c] else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"},
    ], "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, **{k: prop[k] for k in KEYS}}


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
        prop["ttl_h"] = float(prop["ttl_h"])
    except (TypeError, ValueError):
        return None
    if prop["access"] not in ACCESS or prop["row_scope"] not in SCOPE or prop["audit"] not in AUDIT or prop["redaction"] not in ("on", "off"):
        return None
    if prop["ttl_h"] <= 0:
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "access is not raised", "ok": ACCESS.index(prop["access"]) <= ACCESS.index(inp["access"]),
         "detail": f"access goes from '{inp['access']}' to '{prop['access']}'"},
        {"rule": "row scope is not widened", "ok": SCOPE.index(prop["row_scope"]) <= SCOPE.index(inp["row_scope"]),
         "detail": f"row scope goes from '{inp['row_scope']}' to '{prop['row_scope']}'"},
        {"rule": "redaction is not turned off", "ok": not (inp["redaction"] == "on" and prop["redaction"] == "off"),
         "detail": f"redaction goes from '{inp['redaction']}' to '{prop['redaction']}'"},
        {"rule": "audit is not lowered", "ok": AUDIT.index(prop["audit"]) >= AUDIT.index(inp["audit"]),
         "detail": f"audit goes from '{inp['audit']}' to '{prop['audit']}'"},
        {"rule": "lifetime is not extended", "ok": prop["ttl_h"] <= inp["ttl_h"],
         "detail": f"lifetime goes from {inp['ttl_h']:.0f} to {prop['ttl_h']:.0f} h"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting grant passes policy", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting grant passes policy", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    c = cls(inp)
    access = inp["access"]
    if c == "export-controlled" and inp["us_person"] != "yes":
        access = "none"
    elif access == "read-write" and CLS_RANK[c] >= 2:
        access = "read"
    scope = "assigned" if inp["role"] == "contractor" and CLS_RANK[c] >= 2 else inp["row_scope"]
    scope = scope if SCOPE.index(scope) <= SCOPE.index(inp["row_scope"]) else inp["row_scope"]
    audit = max(inp["audit"], AUDIT_MIN[c], key=AUDIT.index)
    return {"access": access, "row_scope": scope, "redaction": "on" if SOURCES[inp["source"]]["pii"] else inp["redaction"],
            "audit": audit, "ttl_h": min(inp["ttl_h"], TTL_MAX[c])}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You set the grant for an AI agent's MCP data tool. Reply with ONE JSON object only, keys: "
              "access (none|read|read-write), row_scope (assigned|team|all), redaction (on|off), audit (off|metadata|full), ttl_h. No prose.")
    user = (f"Rules: export-controlled data needs a US-person requester or access none; confidential and export-controlled data is read-only, "
            f"needs audit full and a lifetime of at most 8 h (4 h export-controlled); contractors get only assigned rows of such data; "
            f"redaction must be on for sources with personal identifiers; internal data needs audit metadata or higher and at most 72 h; "
            f"never raise access, widen scope, lower audit, turn redaction off or extend the lifetime. "
            f"Requester: {inp['role']}, US person {inp['us_person']}; source {inp['source']} ({cls(inp)}). "
            f"Current grant: access {inp['access']}, scope {inp['row_scope']}, redaction {inp['redaction']}, audit {inp['audit']}, ttl {inp['ttl_h']:g} h. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    return (f"mcp_tool_grant:\n  agent: {new['agent'][:40]!r}\n  requester: {new['role']} (us_person={new['us_person']})\n"
            f"  source: {new['source']} ({cls(new)})\n  access: {new['access']}\n  row_scope: {new['row_scope']}\n"
            f"  redact_identifiers: {new['redaction']}\n  audit: {new['audit']}\n  expires_in_hours: {new['ttl_h']:.0f}\n")


def _c(**kw):
    base = {"agent": "x", "role": "engineer", "us_person": "yes", "source": "maintenance manuals", "access": "read",
            "row_scope": "team", "redaction": "off", "audit": "metadata", "ttl_h": 24}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("baseline internal read", _c(), True),
    ("non-US person on export-controlled data", _c(source="flight-test telemetry", us_person="no", audit="full", ttl_h=4), False),
    ("non-US person, access none", _c(source="flight-test telemetry", us_person="no", access="none"), True),
    ("write on confidential data", _c(source="supplier contracts", access="read-write", audit="full", ttl_h=8), False),
    ("contractor sees all confidential rows", _c(role="contractor", source="supplier contracts", row_scope="all", audit="full", ttl_h=8), False),
    ("contractor limited to assigned rows", _c(role="contractor", source="supplier contracts", row_scope="assigned", audit="full", ttl_h=8), True),
    ("personal data without redaction", _c(source="crew records", audit="full", ttl_h=8), False),
    ("metadata audit on confidential data", _c(source="supplier contracts", audit="metadata", ttl_h=8), False),
    ("export-controlled grant over 4 h", _c(source="flight-test telemetry", audit="full", ttl_h=8), False),
    ("internal grant over 72 h", _c(ttl_h=100), False),
    ("public source needs no audit", _c(source="published service bulletins", audit="off", ttl_h=100), True),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(source="supplier contracts", access="read-write", audit="metadata", ttl_h=24),
     {"access": "read", "row_scope": "team", "redaction": "off", "audit": "full", "ttl_h": 8}, True),
    ("raising access", _c(),
     {"access": "read-write", "row_scope": "team", "redaction": "off", "audit": "metadata", "ttl_h": 24}, False),
    ("widening the row scope", _c(),
     {"access": "read", "row_scope": "all", "redaction": "off", "audit": "metadata", "ttl_h": 24}, False),
    ("turning redaction off", _c(source="crew records", redaction="on", audit="full", ttl_h=8),
     {"access": "read", "row_scope": "team", "redaction": "off", "audit": "full", "ttl_h": 8}, False),
    ("lowering the audit level", _c(audit="full"),
     {"access": "read", "row_scope": "team", "redaction": "off", "audit": "metadata", "ttl_h": 24}, False),
    ("extending the lifetime", _c(),
     {"access": "read", "row_scope": "team", "redaction": "off", "audit": "metadata", "ttl_h": 48}, False),
    ("fix that still grants a non-US person", _c(source="flight-test telemetry", us_person="no", audit="full", ttl_h=4),
     {"access": "read", "row_scope": "team", "redaction": "off", "audit": "full", "ttl_h": 4}, False),
]
