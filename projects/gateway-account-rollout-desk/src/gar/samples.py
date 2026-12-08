"""Six invented accounts: config snapshot, 14 days of usage and open tickets. Usage is generated, not random."""

from __future__ import annotations

GOOD_CFG = """model_list:
  - model_name: chat-main
    litellm_params: {model: openai/gpt-4o, api_key: os.environ/OPENAI_API_KEY, rpm: 600}
  - model_name: chat-main
    litellm_params: {model: anthropic/claude-sonnet, api_key: os.environ/ANTHROPIC_API_KEY, rpm: 400}
router_settings:
  num_retries: 2
  timeout: 30
  redis_host: os.environ/REDIS_HOST
general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
  database_url: os.environ/DATABASE_URL
litellm_settings:
  success_callback: [langfuse]
  guardrails:
    - guardrail_name: pii-mask
      litellm_params: {guardrail: presidio, mode: pre_call}
teams:
  - {name: support-bot, max_budget: 800, budget_duration: 30d, rpm_limit: 300, spend: 412}
  - {name: search, max_budget: 600, budget_duration: 30d, rpm_limit: 200, spend: 233}
  - {name: internal-tools, max_budget: 300, budget_duration: 30d, tpm_limit: 100000, spend: 96}
account: {replicas: 2, renewal_days: 140, teams_total: 3, teams_active: 3}
"""


def _cfg(**sub: tuple[str, str]) -> str:
    out = GOOD_CFG
    for old, new in sub.values():
        assert old in out, old
        out = out.replace(old, new)
    return out


CONFIGS = {
    "harbor-retail": GOOD_CFG,
    "pine-analytics": _cfg(
        a=("  - {name: support-bot, max_budget: 800, budget_duration: 30d, rpm_limit: 300, spend: 412}\n  - {name: search, max_budget: 600, budget_duration: 30d, rpm_limit: 200, spend: 233}\n",
           "  - {name: support-bot, rpm_limit: 300, spend: 412}\n  - {name: search, rpm_limit: 200, spend: 233}\n"),
        b=("{replicas: 2, renewal_days: 140", "{replicas: 2, renewal_days: 75"),
        c=("  guardrails:\n    - guardrail_name: pii-mask\n      litellm_params: {guardrail: presidio, mode: pre_call}\n", "")),
    "summit-health": _cfg(
        a=("api_key: os.environ/OPENAI_API_KEY, rpm: 600", "api_key: sk-proj-live-0000, rpm: 600"),
        b=("  redis_host: os.environ/REDIS_HOST\n", ""),
        c=("{name: support-bot, max_budget: 800, budget_duration: 30d, rpm_limit: 300, spend: 412}", "{name: nurse-chat, max_budget: 800, budget_duration: 30d, spend: 412}"),
        d=("{replicas: 2, renewal_days: 140, teams_total: 3, teams_active: 3}", "{replicas: 3, renewal_days: 38, teams_total: 3, teams_active: 1}")),
    "ridge-logistics": _cfg(
        a=("{name: internal-tools, max_budget: 300, budget_duration: 30d, tpm_limit: 100000, spend: 96}", "{name: routing, max_budget: 300, budget_duration: 30d, tpm_limit: 100000, spend: 300}"),
        b=("{replicas: 2, renewal_days: 140, teams_total: 3, teams_active: 3}", "{replicas: 2, renewal_days: 29, teams_total: 3, teams_active: 3}")),
    "lantern-edu": _cfg(
        a=("  - model_name: chat-main\n    litellm_params: {model: anthropic/claude-sonnet, api_key: os.environ/ANTHROPIC_API_KEY, rpm: 400}\n", ""),
        b=("  num_retries: 2\n  timeout: 30\n", "")),
    "copper-fintech": _cfg(
        a=("  guardrails:\n    - guardrail_name: pii-mask\n      litellm_params: {guardrail: presidio, mode: pre_call}\n", ""),
        b=("{replicas: 2, renewal_days: 140, teams_total: 3, teams_active: 3}", "{replicas: 2, renewal_days: 95, teams_total: 3, teams_active: 3}")),
}

# base requests/day, change factor in the last 7 days, 429 share, 5xx share, auth share (per request)
USAGE_PARAMS = {
    "harbor-retail": (9000, 1.08, 0.004, 0.003, 0.0005),
    "pine-analytics": (4200, 0.97, 0.003, 0.004, 0.0),
    "summit-health": (6000, 0.55, 0.09, 0.01, 0.004),
    "ridge-logistics": (5200, 0.78, 0.01, 0.005, 0.0),
    "lantern-edu": (3800, 0.95, 0.002, 0.055, 0.0),
    "copper-fintech": (7000, 1.02, 0.004, 0.003, 0.0),
}


def usage(account_id: str) -> list[dict]:
    base, factor, r429, r5, ra = USAGE_PARAMS[account_id]
    rows = []
    for d in range(14):
        wobble = (d * 7 % 5 - 2) * 0.015
        n = round(base * ((factor if d >= 7 else 1) + wobble))
        rows.append({"day": d - 13, "requests": n, "e429": round(n * r429) if d >= 7 else round(n * 0.002),
                     "e5xx": round(n * r5), "eauth": round(n * ra), "spend": round(n * 0.0092, 2)})
    return rows


TICKETS = {
    "harbor-retail": [],
    "pine-analytics": [
        {"id": "T-101", "text": "Would like per-team cost reports exported to our warehouse every night.", "status": "open", "open_hours": 30}],
    "summit-health": [
        {"id": "T-201", "text": "Requests return 429 for the whole nurse-chat team at 9am every day.", "status": "open", "open_hours": 96},
        {"id": "T-202", "text": "We keep getting rejected after lunch even though we are far under our provider quota.", "status": "open", "open_hours": 52},
        {"id": "T-203", "text": "Is there a way to see which replica returned a rate limit error?", "status": "open", "open_hours": 20}],
    "ridge-logistics": [
        {"id": "T-301", "text": "Team routing says budget has been exceeded but finance approved more last week.", "status": "open", "open_hours": 60},
        {"id": "T-302", "text": "All calls from the routing team just stopped working this morning.", "status": "open", "open_hours": 6}],
    "lantern-edu": [
        {"id": "T-401", "text": "Responses from the upstream provider keep returning 503 around midnight.", "status": "open", "open_hours": 40},
        {"id": "T-402", "text": "Is there a way to pin a model per customer tenant?", "status": "open", "open_hours": 12}],
    "copper-fintech": [
        {"id": "T-501", "text": "Can we get support for a custom guardrail that masks account numbers?", "status": "open", "open_hours": 18}],
}

META = {
    "harbor-retail": ("Harbor Retail", "Support bot and search for a retailer; steady, renewal far off."),
    "pine-analytics": ("Pine Analytics", "Analytics vendor; teams were never given budgets."),
    "summit-health": ("Summit Health", "Clinical chat on three replicas; traffic is falling and 429s are rising."),
    "ridge-logistics": ("Ridge Logistics", "Routing assistant; one team ran out of budget and renewal is a month away."),
    "lantern-edu": ("Lantern Education", "Tutoring app on a single provider; upstream 503s at night."),
    "copper-fintech": ("Copper Fintech", "Healthy usage; no guardrails and a feature request."),
}

EXPECTED = {"harbor-retail": "healthy", "pine-analytics": "watch", "summit-health": "at_risk",
            "ridge-logistics": "at_risk", "lantern-edu": "watch", "copper-fintech": "healthy"}
EXPECTED_THEMES = {"T-101": "feature_gap", "T-201": "rate_limit", "T-202": "rate_limit", "T-203": "feature_gap", "T-301": "budget",
                   "T-302": "budget", "T-401": "provider_outage", "T-402": "feature_gap", "T-501": "feature_gap"}

ACCOUNTS = [{"id": k, "name": v[0], "blurb": v[1]} for k, v in META.items()]
