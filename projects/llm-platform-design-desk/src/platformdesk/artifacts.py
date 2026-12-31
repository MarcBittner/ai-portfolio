from .model import Discovery


def files(d: Discovery, r: dict) -> dict[str, str]:
    best = r["best"]
    if best is None:
        return {}
    low, high = sum(p["low"] for p in r["roadmap"]), sum(p["high"] for p in r["roadmap"])
    gpus = best["tensor_parallel"] * best["pipeline_parallel"]
    summary = "\n".join([
        "# Executive readout (made-up customer)",
        "",
        f"- Serve {d.model} at {d.peak_rps:g} requests a second for {d.tenants} tenants.",
        f"- {best['gpus']} x {best['gpu']} on {best['nodes']} nodes, about ${best['usd_month']:,} a month (example prices).",
        f"- {low} to {high} person-days of work, in {len(r['roadmap'])} phases.",
        f"- Decide next: {r['questions'][0] if r['questions'] else 'approve the pilot.'}",
    ])
    arch = ["# Reference architecture", "", "## Requirements", ""]
    arch += [f"- {k}: {v}" for k, v in d.model_dump().items()]
    arch += ["", "## Decisions", "", "| Area | Choice | How | Why |", "| --- | --- | --- | --- |"]
    arch += [f"| {x['area']} | {x['choice']} | {x['mode']} | {x['why']} |" for x in r["decisions"]]
    arch += ["", "## Capacity", "",
             f"{best['replicas']} replicas (one spare), {gpus} x {best['gpu']} each, limited by {best['bound_by']}, "
             + f"{best['in_flight']} requests in flight at peak.", "", "## Plan", ""]
    arch += [f"{i}. {p['phase']}: {p['low']} to {p['high']} person-days. Done when: {p['exit']}."
             for i, p in enumerate(r["roadmap"], 1)]
    arch += ["", "## Open questions", ""] + [f"- {q}" for q in r["questions"] or ["None."]]
    lab = "\n".join([
        "# Lab validation plan",
        "",
        f"1. One replica: tensor parallel {best['tensor_parallel']}, {d.precision}, {best['gpu']}.",
        f"2. Replay prompts of about {d.prompt_tokens} tokens with {d.output_tokens} out, {d.prefix_reuse:.0%} shared prefix.",
        f"3. Raise load until first token passes {d.ttft_s:g} s or a user gets under {d.tokens_per_s_user:g} tokens a second.",
        "4. Record output tokens per second per GPU (on an H100 for this sheet) and type it in.",
        "5. Kill one replica at peak and record how long requests fail.",
    ])
    serving = f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: vllm-{d.model}
spec:
  replicas: {best['replicas']}
  selector: {{matchLabels: {{app: vllm-{d.model}}}}}
  template:
    metadata: {{labels: {{app: vllm-{d.model}}}}}
    spec:
      containers:
      - name: vllm
        image: {'registry.internal/' if d.air_gapped else ''}vllm/vllm-openai:PINNED
        args: ["--model=/models/{d.model}", "--tensor-parallel-size={best['tensor_parallel']}",
               "--pipeline-parallel-size={best['pipeline_parallel']}", "--enable-prefix-caching"]
        resources:
          limits:
            {'amd.com/gpu' if best['vendor'] == 'AMD' else 'nvidia.com/gpu'}: {min(gpus, 8)}
"""
    if best["pipeline_parallel"] > 1:
        serving = "# Sketch only: a multi-node replica needs a group controller (LeaderWorkerSet) and Ray.\n" + serving
    gateway = "model_list:\n" + "".join([
        f"- model_name: {d.model}\n",
        f"  litellm_params: {{model: hosted_vllm/{d.model}, api_base: http://vllm-{d.model}:8000/v1}}\n",
        "litellm_settings:\n  num_retries: 2\ngeneral_settings:\n  store_prompts_in_spend_logs: false\n",
        f"# one key per tenant ({d.tenants}), each with rpm_limit, tpm_limit and max_budget\n",
    ])
    return {"executive-readout.md": summary, "reference-architecture.md": "\n".join(arch), "lab-plan.md": lab,
            "vllm-deployment.yaml": serving, "gateway-config.yaml": gateway}
