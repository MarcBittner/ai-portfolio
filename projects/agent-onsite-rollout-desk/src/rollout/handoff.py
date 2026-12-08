"""Deployment bundle and integration guide generated from the same config the agent runs on."""

from . import sites


def bundle(site: str, cfg: dict) -> dict:
    env = "\n".join([
        f"  MODEL_ENDPOINT: {cfg['model_endpoint']}",
        f"  OIDC_GROUPS_CLAIM: {cfg['groups_claim']}",
        f"  WAREHOUSE_TIMEOUT_MS: \"{cfg['warehouse_timeout_ms']}\"",
        f"  AGENT_MAX_STEPS: \"{cfg['max_steps']}\"",
    ])
    if sites.SITES[site]["runtime"] == "compose":
        indented = env.replace("\n", "\n    ")
        manifest = (
            "# docker-compose.yml\nservices:\n  agent:\n"
            "    image: registry.internal/agent:1.0\n    read_only: true\n"
            "    networks: [internal]\n    environment:\n    " + indented +
            "\n  local-model:\n    image: registry.internal/llama-server:1.0\n"
            "    networks: [internal]\nnetworks:\n  internal:\n    internal: true\n"
        )
    else:
        allow = "\n".join(f"    - to: [{{podSelector: {{matchLabels: {{app: {h}}}}}}}]"
                          for h in cfg["egress"])
        manifest = (
            "# agent.yaml\napiVersion: v1\nkind: ConfigMap\nmetadata: {name: agent-config}\n"
            f"data:\n{env}\n---\napiVersion: networking.k8s.io/v1\nkind: NetworkPolicy\n"
            "metadata: {name: agent-egress}\nspec:\n  podSelector: {matchLabels: {app: agent}}\n"
            f"  policyTypes: [Egress]\n  egress:\n{allow}\n"
        )
    guide = "\n".join([
        f"# Integration guide: {sites.SITES[site]['customer']}",
        f"Environment: {sites.SITES[site]['label']}. {sites.SITES[site]['data_path']}",
        f"1. Identity: read the '{cfg['groups_claim']}' claim; trusted keys: "
        f"{', '.join(cfg['trusted_kids'])}. Refresh keys on an unknown key id.",
        f"2. Network: the agent may reach only: {', '.join(cfg['egress'])}.",
        f"3. CRM: send '{cfg['crm_id_field']}'. Warehouse timeout "
        f"{cfg['warehouse_timeout_ms']} ms.",
        "4. Writes (tickets) are drafted and wait for a person.",
        "5. On failure: open the trace, find the first failed span, match its code in the "
        "runbook, change one thing, rerun the preflight.",
    ])
    return {"manifest": manifest, "guide": guide}
