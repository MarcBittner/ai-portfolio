"""Analyze a customer, generate the flow and checklist, validate. The model proposes; code checks."""

from __future__ import annotations

import re

from idflow import llm
from idflow.corpus import Customer
from idflow.flow import (
    SUPPORTED_HASHES,
    build_flow,
    check_flow,
    exchange,
    factor_ranking,
    integration_script,
    parse_requirements,
    policy,
    run_login,
    script_parses,
)
from idflow.health import apply_fix, diagnose, risks

MAX_TOKENS = 60
MODEL_KEYS = ("primary_method", "agent_ttl_min", "users_k", "legacy_hash")


def numbers_supported(text: str, allowed: list[float]) -> bool:
    for raw in re.findall(r"[0-9][0-9,]*\.?[0-9]*", text):
        x = float(raw.replace(",", ""))
        if not any(abs(x - a) <= max(0.006, 0.01 * abs(a)) for a in allowed):
            return False
    return True


def _close(a, b) -> bool:
    if isinstance(b, str) or b is None:
        return a == b
    try:
        return abs(float(a) - float(b)) <= max(1e-6, 0.01 * abs(float(b)))
    except (TypeError, ValueError):
        return False


def extract_requirements(c: Customer, use_model: bool, visitor: str) -> dict:
    """Rules always produce the values; a model reading is kept only where it agrees with them."""
    rules = parse_requirements(c.notes)
    if not (use_model and llm.enabled()):
        return {**rules, "source": "offline rules (patterns over the call notes)", "rejected_fields": []}
    system = "Extract requirements from call notes. Reply with one JSON object only."
    prompt = (f"{c.notes}\n\nJSON keys: primary_method (passkey, magic_link or otp), "
              "agent_ttl_min, users_k (thousands), legacy_hash. No units.")
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=MAX_TOKENS)
    except llm.LimitReached:
        reply = None
    got = llm.parse_json(reply.text) if reply else None
    if not got:
        return {**rules, "source": llm.label(reply, rejected=reply is not None), "rejected_fields": []}
    bad = [k for k in MODEL_KEYS if not _close(got.get(k), rules[k])]
    note = (f"; {len(MODEL_KEYS) - len(bad)} of {len(MODEL_KEYS)} fields confirmed by the notes, "
            f"rejected: {', '.join(bad)} (values taken from the notes instead)") if bad else \
        f"; all {len(MODEL_KEYS)} fields confirmed by the notes"
    return {**rules, "source": llm.label(reply) + note, "rejected_fields": bad}


def pick_factor(req: dict, use_model: bool, visitor: str) -> dict:
    ranked = factor_ranking(req)
    rule = {"factor": ranked[0], "source": "offline rules (phishing-resistant first when the "
            "primary method is a passkey, otherwise an authenticator code)",
            "reason": None, "rejected": None}
    if not (use_model and llm.enabled()):
        return rule
    system = "You advise on step-up authentication. Reply with one JSON object only."
    prompt = (f"Allowed step-up factors: {', '.join(ranked)}. Primary sign-in: "
              f"{req['primary_method']}. No SMS. Pick one; reason under 12 words. "
              '{"pick": "<factor>", "reason": "<reason>"}')
    try:
        reply = llm.chat(system, prompt, visitor, max_tokens=MAX_TOKENS)
    except llm.LimitReached:
        reply = None
    got = llm.parse_json(reply.text) if reply else None
    reason = str(got.get("reason", "")) if got else ""
    allowed = [float(req["agent_ttl_min"])] + ([float(req["users_k"])] if req["users_k"] else [])
    if got and got.get("pick") in ranked and reason and numbers_supported(reason, allowed):
        return {"factor": got["pick"], "source": llm.label(reply), "reason": reason, "rejected": None}
    why = (f"model proposed {got.get('pick') if got else 'unparseable text'}; "
           "not usable, so the rule choice stands") if reply else None
    return {**rule, "source": llm.label(reply, rejected=reply is not None), "rejected": why}


def analyze(c: Customer, use_model: bool = False, visitor: str = "") -> dict:
    req = extract_requirements(c, use_model, visitor)
    pol = policy(req, c, factor_ranking(req)[0])
    findings = diagnose(c, pol)
    return {"customer": c.id, "title": c.title, "requirements": req, "findings": findings,
            "risks": risks(c, req, pol, findings)}


def _checklist(c: Customer, pol: dict, findings: list[dict], req: dict) -> list[dict]:
    cfg, codes = c.config, {f["code"]: f for f in findings}

    def state(code):
        return "blocked: " + codes[code]["title"] if code in codes else "validated on the samples"

    lazy = sum(u["hash"] in SUPPORTED_HASHES for u in cfg["users"])
    return [
        {"item": f"Directory connection: audience {cfg['saml']['sp_entity_id']}, "
                 f"ACS {cfg['saml']['acs_url']}", "owner": "customer IT",
         "status": state("saml_audience_mismatch")},
        {"item": "Register redirect URIs: " + ", ".join(cfg["oidc"]["redirect_uris"]),
         "owner": "customer engineering", "status": state("redirect_uri_wildcard")},
        {"item": f"Import users: {lazy} of {len(cfg['users'])} sampled rows migrate lazily, "
                 "the rest need a forced reset", "owner": "solutions engineer",
         "status": state("weak_hash_migration")},
        {"item": f"MCP server audience {pol['aud']}; scopes issued only inside the user's grants",
         "owner": "customer engineering", "status": state("scope_escalation")},
        {"item": f"Agent token lifetime at most {pol['max_ttl_s']} s",
         "owner": "customer security", "status": state("token_lifetime_excess")},
        {"item": f"Step-up ({pol['stepup_factor']}) before {', '.join(pol['sensitive'])}",
         "owner": "customer security", "status": state("stepup_bypass")},
        {"item": "Cutover date and sunset of the legacy provider", "owner": "account executive",
         "status": "open: not in the notes"},
    ]


def generate(c: Customer, use_model: bool = False, visitor: str = "") -> dict:
    a = analyze(c, use_model, visitor)
    req = a["requirements"]
    pick = pick_factor(req, use_model, visitor)
    pol = policy(req, c, pick["factor"])
    findings = diagnose(c, pol)
    a = {**a, "findings": findings, "risks": risks(c, req, pol, findings)}
    flow = build_flow(req, c, pick["factor"])
    logins = []
    for p in c.config["logins"]:
        r = run_login(flow, c.config, p)
        ok = r["outcome"] == p["expect"] and (p["acr"] is None or r["acr"] == p["acr"])
        logins.append({"label": p["label"], "expected": p["expect"], "outcome": r["outcome"],
                       "acr": r["acr"], "asked": r["asked"], "pass": ok, "trace": r["trace"]})
    script = integration_script(c, pol)
    codes = {f["code"] for f in findings}
    flow_problems = check_flow(flow)
    checks = [
        ("Flow graph is valid: every step reachable and ends in a session or a deny, step-up "
         "comes before the session", not flow_problems, "; ".join(flow_problems) or "no problem found"),
        (f"Mock login replay: {sum(x['pass'] for x in logins)} of {len(logins)} recorded logins "
         "reach the expected outcome", all(x["pass"] for x in logins),
         "; ".join(f"{x['label']}: {x['outcome']}" for x in logins if not x["pass"])
         or "all as expected"),
        ("Recorded SAML assertions are accepted", "saml_audience_mismatch" not in codes,
         _ev(findings, "saml_audience_mismatch", "audience, recipient and signature match")),
        ("Every OIDC redirect URI is an exact https URL", "redirect_uri_wildcard" not in codes,
         _ev(findings, "redirect_uri_wildcard", "exact URIs only")),
        ("Every legacy hash is migratable or marked for reset", "weak_hash_migration" not in codes,
         _ev(findings, "weak_hash_migration", "no stranded user in the sample")),
        ("Agent tokens stay inside request AND user grants AND manifest", "scope_escalation" not in codes,
         _ev(findings, "scope_escalation", f"{len(c.config['agent']['exchanges'])} recorded exchanges replayed")),
        (f"Agent token lifetime at most {pol['max_ttl_s']} s", "token_lifetime_excess" not in codes,
         _ev(findings, "token_lifetime_excess", "within the limit")),
        ("No sensitive scope without a completed step-up", "stepup_bypass" not in codes,
         _ev(findings, "stepup_bypass", "none issued without step-up")),
        ("Generated integration code parses", script_parses(script),
         f"{len(script.splitlines())} lines"),
    ]
    checks = [{"check": n, "pass": bool(ok), "detail": d} for n, ok, d in checks]
    ready = all(x["pass"] for x in checks)
    return {"analysis": a, "status": "READY" if ready else "NOT READY", "checks": checks,
            "plan": {"factor": pick, "policy": pol, "flow": flow, "logins": logins,
                     "checklist": _checklist(c, pol, findings, req), "script": script}}


def _ev(findings: list[dict], code: str, ok: str) -> str:
    f = next((f for f in findings if f["code"] == code), None)
    return "; ".join(f["evidence"]) if f else ok


def fix_and_rerun(c: Customer, code: str, use_model: bool = False, visitor: str = "") -> dict:
    before = generate(c, use_model, visitor)
    pol = before["plan"]["policy"]
    after = generate(apply_fix(c, pol, code), use_model, visitor)

    def head(r):
        return {"status": r["status"], "failed": [x["check"] for x in r["checks"] if not x["pass"]]}
    return {"code": code, "before": head(before), "after": head(after), "result": after}


def token_playground(c: Customer, user: str, requested: list[str], stepup: bool) -> dict:
    req = parse_requirements(c.notes)
    pol = policy(req, c, factor_ranking(req)[0])
    return exchange(pol, c.config["agent"]["grants"], user, requested, stepup)


__all__ = ["analyze", "generate", "fix_and_rerun", "token_playground"]
