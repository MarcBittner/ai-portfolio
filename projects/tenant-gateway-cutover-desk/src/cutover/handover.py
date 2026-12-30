"""The files left with the customer. Names are restricted by schema.py, so they are safe to place in YAML."""

from .report import report
from .schema import Scenario
from .sim import allowed_route


def gateway_config(s: Scenario) -> str:
    pools = {p.name: p for p in s.pools}
    lines, fallbacks = ["# LiteLLM proxy config", "model_list:"], []
    for t in s.tenants:
        groups = []
        for i, name in enumerate(allowed_route(s, t), 1):
            pool, group = pools[name], f"{t.name}-{i}"
            groups.append(group)
            model = f"openai/{pool.model}" if pool.external else f"hosted_vllm/{pool.model}"
            base = "os.environ/OUTSIDE_API_BASE" if pool.external else f"http://{pool.name}.llm.svc:8000/v1"
            key = "os.environ/OUTSIDE_API_KEY" if pool.external else "os.environ/VLLM_API_KEY"
            lines += [f"  - model_name: {group}", "    litellm_params:", f"      model: {model}",
                      f"      api_base: {base}", f"      api_key: {key}"]
        if len(groups) > 1:
            fallbacks.append(f"    - {groups[0]}: [{', '.join(groups[1:])}]")
    lines += ["router_settings:", "  num_retries: 1"]
    if fallbacks:
        lines += ["  fallbacks:", *fallbacks]
    lines += ["litellm_settings:", "  cache: true", "  cache_params:", "    type: redis",
              "    mode: default_off   # each request opts in; the cache key includes the tenant's model group"]
    return "\n".join(lines) + "\n"


def tenant_keys(s: Scenario) -> str:
    out = ["#!/bin/sh", "# One virtual key per tenant. LITELLM_URL and LITELLM_MASTER_KEY come from the environment.",
           "set -eu"]
    for t in s.tenants:
        groups = [f'"{t.name}-{i}"' for i in range(1, len(allowed_route(s, t)) + 1)]
        tpm = t.rpm_limit * (t.input_tokens + t.output_tokens)
        out.append(f'curl -fsS "$LITELLM_URL/key/generate" -H "Authorization: Bearer $LITELLM_MASTER_KEY" '
                   f"-H 'Content-Type: application/json' \\\n  -d '{{\"key_alias\":\"{t.name}\","
                   f"\"models\":[{','.join(groups)}],\"rpm_limit\":{t.rpm_limit},\"tpm_limit\":{tpm}}}'")
    return "\n".join(out) + "\n"


def autoscaling(s: Scenario) -> str:
    docs = []
    for p in s.pools:
        if p.external:
            continue
        docs.append(f"""apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {p.name}
  namespace: llm
spec:
  scaleTargetRef: {{apiVersion: apps/v1, kind: Deployment, name: {p.name}}}
  minReplicas: {max(1, p.min_replicas)}
  maxReplicas: {max(1, p.max_replicas)}
  metrics:
    - type: Pods   # needs prometheus-adapter to expose the vLLM metric
      pods:
        metric: {{name: vllm_num_requests_waiting}}
        target: {{type: AverageValue, averageValue: "5"}}
""")
    return "---\n".join(docs)


def runbook(s: Scenario) -> str:
    r, d = report(s), s.drill
    lines = [
        "# Gateway cutover runbook", "",
        f"Verdict of the simulated drill: **{'GO' if r['go'] else 'NO GO'}**", "",
        (f"Drill: {d.pool} loses {d.replicas_lost} replica(s) from minute {d.start_min} to {d.end_min} while "
         f"{d.surge_tenant} sends {d.surge_factor:g}x its usual traffic."), "", "## Acceptance checks", "",
        *[f"- [{'x' if c['ok'] else ' '}] {c['title']} ({c['detail']})" for c in r["checks"]], "",
        "## Before cutover", "",
        "1. `kubectl -n llm get hpa,deploy` and confirm the replica limits match autoscaling.yaml.",
        "2. Start the proxy with gateway.yaml, then run keys.sh once. Store each key in the tenant's secret store.",
        "3. Send one request per tenant key and read the serving pool in the gateway log.",
        "4. Run the drill on the real cluster with a load test; this file holds simulated figures only.", "",
        "## If a pool fails", "",
        f"1. Check `kubectl -n llm get pods -o wide` for {d.pool}; drain the bad node.",
        "2. Watch the fallback count and the outside-pool spend in the gateway metrics.",
        "3. If tenants are turned away, lower the rate limit of the lowest-priority tenant first.", "",
        "## Roll back", "",
        "Point the applications back at their previous endpoint. They depend on no state held by the gateway.",
    ]
    return "\n".join(lines) + "\n"


def files(s: Scenario) -> dict[str, str]:
    return {"gateway.yaml": gateway_config(s), "keys.sh": tenant_keys(s),
            "autoscaling.yaml": autoscaling(s), "RUNBOOK.md": runbook(s)}
