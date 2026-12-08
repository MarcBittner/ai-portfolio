"""Render an approved policy as a LiteLLM-style router config (illustrative, not deployed)."""

from .catalog import MODELS

STRATEGY = {"cheapest": "cost-based-routing", "fastest": "latency-based-routing",
            "headroom": "usage-based-routing"}


def router_yaml(policy: dict) -> str:
    lines = ["model_list:"]
    for m in MODELS:
        tpm = int(m.tpm_m * 1_000_000 * policy["reserved_capacity"])
        lines += [f"  - model_name: {m.tier}",
                  f"    litellm_params: {{model: {m.vendor}/{m.id}, tpm: {tpm}}}"]
    lines += ["router_settings:", f"  routing_strategy: {STRATEGY[policy['routing']]}",
              f"  num_retries: {2 if policy['fallback'] else 0}"]
    if policy["downshift_agent"]:
        lines.append("  fallbacks: [{deep: [standard]}]")
    lines += ["litellm_settings:",
              f"  cache: {'false' if policy['cache'] == 'off' else 'true'}",
              f"# prompt-prefix caching: {'on' if policy['cache'] == 'prefix' else 'off'}",
              f"# priority queue (interactive first): {str(policy['priority_queue']).lower()}"]
    return "\n".join(lines) + "\n"
