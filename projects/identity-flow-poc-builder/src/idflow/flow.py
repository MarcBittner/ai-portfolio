"""Requirements, the generated flow, the mock login runner and the agent token exchange."""

from __future__ import annotations

import ast
import re

from idflow.corpus import Customer

METHODS = {"passkeys": "passkey", "magic links": "magic_link", "email codes": "otp"}
SUPPORTED_HASHES = {"bcrypt", "pbkdf2", "scrypt", "argon2"}
FACTORS = ["passkey", "totp", "push"]


def parse_requirements(notes: str) -> dict:
    primary = re.search(r"want (passkeys|magic links|email codes) first", notes)
    users = re.search(r"([0-9]+) thousand", notes)
    ttl = re.search(r"expire within ([0-9]+) minutes", notes)
    legacy = re.search(r"with (\w+) password hashes", notes)
    sensitive = re.findall(r"(\w+:\w+) needs step-up", notes)
    profile = re.search(r"collect ([a-z ]+?) after first sign-in", notes)
    return {
        "primary_method": METHODS[primary.group(1)] if primary else "passkey",
        "agent_ttl_min": int(ttl.group(1)) if ttl else 10,
        "users_k": int(users.group(1)) if users else None,
        "legacy_hash": legacy.group(1).lower() if legacy else None,
        "sensitive_scopes": sensitive,
        "excluded_factors": ["sms"] if re.search(r"no SMS", notes) else [],
        "profile_fields": re.split(r" and ", profile.group(1)) if profile else [],
        "sso_protocols": sorted(set(re.findall(r"through (SAML|OIDC)", notes))),
        "directory": sorted(set(re.findall(r"(Entra ID|Google Workspace|Active Directory)", notes))),
    }


def factor_ranking(req: dict) -> list[str]:
    order = FACTORS if req["primary_method"] == "passkey" else ["totp", "passkey", "push"]
    return [f for f in order if f not in req["excluded_factors"]]


def fallback_method(req: dict) -> str:
    return "magic_link" if req["primary_method"] == "passkey" else "otp"


def policy(req: dict, c: Customer, factor: str) -> dict:
    cfg = c.config
    return {"agent": "assistant", "aud": f"https://mcp.{cfg['host']}",
            "max_ttl_s": req["agent_ttl_min"] * 60,
            "tools": [t["name"] for t in cfg["agent"]["tools"]],
            "sensitive": sorted(t["name"] for t in cfg["agent"]["tools"] if t["sensitive"]),
            "stepup_factor": factor}


def build_flow(req: dict, c: Customer, factor: str) -> dict:
    cfg = c.config
    proto = "saml" if "SAML" in req["sso_protocols"] else "oidc"
    steps = {
        "identify": {"type": "identify", "fields": ["email"], "next": "route"},
        "route": {"type": "route_by_domain", "sso_domains": [cfg["staff_domain"]],
                  "sso": "sso", "default": "auth"},
        "sso": {"type": "sso", "protocol": proto, "next": "profile", "on_fail": "deny"},
        "auth": {"type": "primary_auth",
                 "methods": [req["primary_method"], fallback_method(req)],
                 "next": "profile", "on_fail": "legacy"},
        "legacy": {"type": "legacy_password", "hash": req["legacy_hash"], "next": "profile",
                   "on_fail": "deny"},
        "profile": {"type": "progressive_profile", "fields": req["profile_fields"],
                    "max_per_login": 1, "next": "stepup"},
        "stepup": {"type": "step_up", "when": "sensitive_scope_requested", "factor": factor,
                   "next": "session", "on_fail": "deny"},
        "session": {"type": "session", "claims": ["sub", "acr", "amr", "tenant"]},
        "deny": {"type": "deny"},
    }
    return {"name": f"{c.id}-login", "version": 1, "start": "identify", "steps": steps}


def check_flow(flow: dict) -> list[str]:
    steps = flow["steps"]
    problems = []
    edges = {k: [v[e] for e in ("next", "on_fail", "sso", "default") if e in v]
             for k, v in steps.items()}
    for k, outs in edges.items():
        for t in outs:
            if t not in steps:
                problems.append(f"{k} points at missing step {t}")
    seen, todo = set(), [flow["start"]]
    while todo:
        n = todo.pop()
        if n in seen or n not in steps:
            continue
        seen.add(n)
        todo += edges[n]
    problems += [f"{k} is unreachable" for k in steps if k not in seen]
    terminal = {k for k, v in steps.items() if v["type"] in ("session", "deny")}
    for k in seen:
        stack, vis = [k], set()
        while stack:
            n = stack.pop()
            if n in terminal:
                break
            if n in vis or n not in steps:
                continue
            vis.add(n)
            stack += edges[n]
        else:
            problems.append(f"{k} cannot reach a session or a deny")
    order = _walk_order(steps, flow["start"])
    if "stepup" not in order or order.index("stepup") > order.index("session"):
        problems.append("no step-up before the session is issued")
    return problems


def _walk_order(steps: dict, start: str) -> list[str]:
    out, n = [], start
    while n in steps and n not in out:
        out.append(n)
        n = steps[n].get("next") or steps[n].get("default")
        if n is None:
            break
    return out


def assertion_problems(saml: dict, a: dict) -> list[str]:
    out = []
    if a["audience"] != saml["sp_entity_id"]:
        out.append(f"audience {a['audience']} is not {saml['sp_entity_id']}")
    if a["recipient"] != saml["acs_url"]:
        out.append(f"recipient {a['recipient']} is not {saml['acs_url']}")
    if not a["signed"]:
        out.append("assertion is not signed")
    if a["age_s"] > 300:
        out.append("assertion is older than 300 s")
    return out


def run_login(flow: dict, cfg: dict, persona: dict) -> dict:
    steps, n, trace = flow["steps"], flow["start"], []
    acr = None
    users = {u["id"]: u for u in cfg["users"]}
    asked: list[str] = []

    def note(text):
        trace.append({"step": n, "type": steps[n]["type"], "note": text})

    while True:
        s = steps[n]
        t = s["type"]
        if t == "identify":
            note(f"identifier {persona['email']}")
            nxt = s["next"]
        elif t == "route_by_domain":
            sso = persona["email"].split("@")[-1] in s["sso_domains"]
            note("directory domain, go to SSO" if sso else "customer domain, go to sign-in")
            nxt = s["sso"] if sso else s["default"]
        elif t == "sso":
            a = next((x for x in cfg["saml"]["assertions"] if x["id"] == persona.get("assertion")), None)
            bad = assertion_problems(cfg["saml"], a) if a else ["no assertion recorded"]
            note("assertion accepted" if not bad else "assertion rejected: " + "; ".join(bad))
            nxt = s["on_fail"] if bad else s["next"]
            acr = None if bad else "sso"
        elif t == "primary_auth":
            got = next((m for m in s["methods"] if m in persona["methods"]), None)
            note(f"{got} verified" if got else "no registered factor, try the old password")
            nxt = s["next"] if got else s["on_fail"]
            acr = got or acr
        elif t == "legacy_password":
            alg = users[persona["user"]]["hash"] if persona.get("user") in users else None
            row = users.get(persona.get("user"), {})
            lazy = alg in SUPPORTED_HASHES
            ok = bool(persona.get("legacy")) and (lazy or bool(row.get("reset_required")))
            note(f"old {alg} hash verified and re-hashed" if ok and lazy
                 else f"old {alg} hash cannot be verified: forced email reset" if ok
                 else f"old {alg} hash cannot be verified and no reset is planned")
            nxt = s["next"] if ok else s["on_fail"]
            acr = ("legacy_migrated" if lazy else "forced_reset") if ok else acr
        elif t == "progressive_profile":
            missing = [f for f in s["fields"] if f not in persona.get("profile", [])]
            asked = missing[: s["max_per_login"]]
            note(f"asks for {asked[0]}" if asked else "nothing to collect")
            nxt = s["next"]
        elif t == "step_up":
            if persona.get("wants_sensitive"):
                ok = persona.get("stepup_ok", True)
                note(f"{s['factor']} " + ("verified" if ok else "failed"))
                nxt = s["next"] if ok else s["on_fail"]
            else:
                note("not needed")
                nxt = s["next"]
        elif t == "session":
            note(f"session issued, acr {acr}")
            return {"outcome": "session", "acr": acr, "asked": asked, "trace": trace}
        else:
            note("denied")
            return {"outcome": "deny", "acr": None, "asked": asked, "trace": trace}
        n = nxt


def exchange(pol: dict, grants: dict, user: str, requested: list[str], stepup: bool,
             ttl_s: int | None = None) -> dict:
    granted = set(grants.get(user, []))
    sens = set(pol["sensitive"])
    issued, denied = [], {}
    for s in requested:
        if s not in pol["tools"]:
            denied[s] = "not in the tool manifest"
        elif s not in granted:
            denied[s] = "the user does not hold it"
        elif s in sens and not stepup:
            denied[s] = "needs step-up"
        else:
            issued.append(s)
    ttl = min(ttl_s or pol["max_ttl_s"], pol["max_ttl_s"])
    return {"issued": issued, "denied": denied,
            "claims": {"sub": user, "act": {"sub": f"agent:{pol['agent']}"}, "aud": pol["aud"],
                       "scope": " ".join(issued), "expires_in": ttl}}


def integration_script(c: Customer, pol: dict) -> str:
    return f'''"""Backend sketch for {c.id}: verify the session, then exchange it for a scoped agent token."""
MCP_AUDIENCE = "{pol['aud']}"
MAX_TTL_S = {pol['max_ttl_s']}
SENSITIVE = {pol['sensitive']!r}

def agent_token(idp, session_jwt, requested, stepup_done):
    claims = idp.verify_session(session_jwt)
    wanted = [s for s in requested if s not in SENSITIVE or stepup_done]
    return idp.token_exchange(subject_token=session_jwt, audience=MCP_AUDIENCE,
                              scope=" ".join(wanted), actor="agent:{pol['agent']}",
                              ttl=min(claims.get("agent_ttl", MAX_TTL_S), MAX_TTL_S))
'''


def script_parses(script: str) -> bool:
    try:
        ast.parse(script)
    except SyntaxError:
        return False
    return True
