"""Pre-deployment architecture review of a customer network, and the capacity sums behind it."""

import math

PROFILES = {
    "harbor": {
        "name": "Harbor (cloud-first insurer)", "egress": "allow_list", "tls_intercept": True, "model_hosting": "gateway_via_proxy",
        "segments": ["cloud-vpc", "datacenter-a"], "idp": "saml", "svc_acct_domain_admin": False, "clock_skew_s": 2,
        "sources": [{"name": "edr", "eps": 120, "lag_p95_s": 20, "parsed": True}, {"name": "windows-auth", "eps": 300, "lag_p95_s": 35, "parsed": True},
                    {"name": "dns", "eps": 900, "lag_p95_s": 40, "parsed": True}, {"name": "idp", "eps": 15, "lag_p95_s": 10, "parsed": True}],
        "alert_ratio": 0.0004, "hardware": {"cpu_cores": 32, "gpu": False},
    },
    "fenwick": {
        "name": "Fenwick (air-gapped manufacturer)", "egress": "deny_all", "tls_intercept": False, "model_hosting": "saas_api",
        "segments": ["datacenter-a", "datacenter-b", "plant-ot"], "idp": "ldap_only", "svc_acct_domain_admin": True, "clock_skew_s": 47,
        "sources": [{"name": "edr", "eps": 400, "lag_p95_s": 300, "parsed": True}, {"name": "windows-auth", "eps": 1500, "lag_p95_s": 650, "parsed": True},
                    {"name": "firewall", "eps": 5200, "lag_p95_s": 90, "parsed": False}, {"name": "proxy", "eps": 700, "lag_p95_s": 60, "parsed": True}],
        "alert_ratio": 0.0009, "hardware": {"cpu_cores": 64, "gpu": False},
    },
}
TIERS = {"small_cpu_model": {"tok_s": 13, "out_tokens": 60, "prompt_s": 2.5}, "cpu_model_3b": {"tok_s": 13, "out_tokens": 120, "prompt_s": 4.0}}
DEDUPE = 0.55
LLM_BAND = 0.30
WORKER_CORES = 4


def capacity(p: dict, dedupe: bool = False, llm_only_unclear: bool = False) -> dict:
    eps = sum(s["eps"] for s in p["sources"])
    alerts_h = eps * 3600 * p["alert_ratio"]
    if dedupe:
        alerts_h *= 1 - DEDUPE
    llm_h = alerts_h * (LLM_BAND if llm_only_unclear else 1)
    t = TIERS["small_cpu_model"]
    secs = t["prompt_s"] + t["out_tokens"] / t["tok_s"]
    workers = math.ceil(llm_h * secs / 3600 / 0.6)
    have = p["hardware"]["cpu_cores"] // WORKER_CORES
    return {"eps": eps, "alerts_per_hour": round(alerts_h), "llm_calls_per_hour": round(llm_h), "seconds_per_call": round(secs, 1),
            "workers_needed": workers, "workers_available": have, "fits": workers <= have}


def review(p: dict) -> dict:
    f = []

    def add(sev: str, key: str, text: str, fix: str) -> None:
        f.append({"severity": sev, "id": key, "finding": text, "fix": fix})

    if p["egress"] == "deny_all" and p["model_hosting"] == "saas_api":
        add("blocker", "egress", "Egress is denied but the model is a hosted API.", "Run a model on site inside the allowed segment; no alert text leaves the network.")
    if p["egress"] == "allow_list" and p["tls_intercept"]:
        add("warn", "tls", "The proxy intercepts TLS; the model gateway call will fail certificate pinning.", "Install the proxy CA on the worker or bypass the gateway host.")
    lag = [s for s in p["sources"] if s["lag_p95_s"] > 120]
    if lag:
        add("warn", "lag", "Slow log sources: " + ", ".join(f"{s['name']} ({s['lag_p95_s']} s)" for s in lag) + ".", "Triage would judge stale data; fix forwarder batching first.")
    raw = [s["name"] for s in p["sources"] if not s["parsed"]]
    if raw:
        add("blocker", "parser", "No parser for: " + ", ".join(raw) + ".", "Write the field mapping before go-live; unparsed sources give the rules empty features.")
    if p["clock_skew_s"] > 5:
        add("warn", "clock", f"Clock skew across sources is {p['clock_skew_s']} s.", "Case timelines would be out of order; require NTP on the collectors.")
    if p["svc_acct_domain_admin"]:
        add("warn", "svc", "The collector's service account is a domain admin.", "Replace with a read-only role; the pilot needs no write access.")
    if p["idp"] != "saml":
        add("warn", "idp", "No SAML identity provider; analyst sign-in is LDAP only.", "Accept local accounts for the pilot with a named owner.")
    base = capacity(p)
    opt = capacity(p, dedupe=True, llm_only_unclear=True)
    if not base["fits"]:
        add("blocker", "capacity", f"Sending every alert to the model needs {base['workers_needed']} workers; hardware holds {base['workers_available']}.",
            f"Deduplicate repeats and send only unclear alerts to the model: {opt['workers_needed']} workers needed.")
    blockers = sum(1 for x in f if x["severity"] == "blocker")
    return {"profile": p["name"], "go": blockers == 0, "blockers": blockers, "findings": f, "capacity": base, "capacity_optimized": opt,
            "topology": [f"collector in {seg} forwards parsed events to the triage worker over TLS" for seg in p["segments"]]
            + ["triage workers and model run inside the customer network" if p["model_hosting"] != "gateway_via_proxy" or p["egress"] == "deny_all" else "triage workers inside; model reached through the allow-listed proxy"]}
