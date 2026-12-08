"""Customer message, vendor ticket, runbook and alert rule. Facts are deterministic; the model may rephrase only the customer message."""

from __future__ import annotations

import re

from . import llm
from .fixtures import Incident

OWNER_WORD = {"provider": "provider", "ours": "we", "customer": "job"}
NUM_RE = re.compile(r"\d+(?:\.\d+)?")

RUNBOOK = {
    "gpu_fell_off_bus": ["nvidia-smi -L on the node: the GPU is missing or errors.",
                         "lspci -s <bus> -vv: header type or revision reads ff.",
                         "dmesg | grep -i xid: look for 79 and any AER fatal error.",
                         "If all three agree: drain the node and open an RMA with those lines attached."],
    "gpu_ecc_failure": ["nvidia-smi -q -d ECC,ROW_REMAPPER: uncorrectable count above 0 or remap failure.",
                        "dmesg | grep -i xid: look for 48, 63, 64.",
                        "A remap failure means no spare rows; a reset will not fix it.",
                        "Drain the node and open an RMA with the nvidia-smi ECC output."],
    "ib_link_flap": ["ibstat / ibdev2netdev: port state and rate (expect 400 Gb/s).",
                     "perfquery: symbol errors and link downed counters over the last day.",
                     "dmesg | grep mlx5: link down/up pairs and cable module events.",
                     "Move the node out of the job and ask the provider to replace the optic and cable."],
    "thermal_throttle": ["nvidia-smi -q -d TEMPERATURE,PERFORMANCE: throttle reasons.",
                         "Count hot GPUs on the node: several together point at airflow.",
                         "Check BMC inlet temperature against peer nodes.",
                         "Cap power as a stopgap and ask the provider for a facility check."],
    "nccl_transport_misconfig": ["grep 'NET/' in the NCCL INFO log: IB expected, Socket means fallback.",
                                 "Check NCCL_IB_DISABLE, NCCL_NET, NCCL_IB_HCA in the job environment.",
                                 "Compare IB port xmit counters: near zero means the fabric is unused.",
                                 "Send the customer the corrected variables; rerun the canary."],
    "bad_placement": ["scontrol show job: list NodeList and map each node to its leaf switch.",
                      "If nodes span leaves and no hardware errors exist, compare busbw with a same-leaf run.",
                      "Requeue with Switches=1 and rerun the canary.",
                      "Raise cluster-wide topology-aware scheduling through a change window."],
}

ALERT = {
    "gpu_fell_off_bus": ('DCGM_FI_DEV_XID_ERRORS{xid="79"} > 0', "0m", "critical"),
    "gpu_ecc_failure": ("increase(DCGM_FI_DEV_ECC_DBE_VOL_TOTAL[1h]) > 0", "0m", "critical"),
    "ib_link_flap": ("increase(node_infiniband_link_downed_total[1h]) > 2", "5m", "warning"),
    "thermal_throttle": ("DCGM_FI_DEV_GPU_TEMP > 85 and on(instance, gpu) DCGM_FI_DEV_CLOCK_THROTTLE_REASONS > 0",
                         "10m", "warning"),
    "nccl_transport_misconfig": ('nccl_canary_transport_info{transport="socket"} == 1', "0m", "warning"),
    "bad_placement": ("nccl_canary_busbw_gbps / 360 < 0.85", "15m", "warning"),
}


def alert_rule(cause: str) -> str:
    expr, hold, sev = ALERT[cause]
    return (f"- alert: {cause.title().replace('_', '')}\n  expr: {expr}\n  for: {hold}\n"
            f"  labels: {{severity: {sev}}}\n  annotations:\n    runbook: runbooks/{cause}.md")


def facts(inc: Incident, analysis: dict) -> list[str]:
    f = analysis["findings"][0] if analysis["findings"] else None
    bw = analysis["busbw"]
    lines = [f"Job {inc.job['name']} on {len(inc.job['nodes'])} nodes, {inc.job['gpus']} GPUs in total.",
             f"Measured bus bandwidth {bw['measured_gbps']} GB/s against {bw['expected_gbps']:.0f} expected "
             f"({bw['deficit_pct']} percent below)."]
    if f:
        lines.append(f"Finding: {f['title']}. Owner: {f['attribution']}.")
    else:
        lines.append("No fault found in kernel logs, GPU health, fabric counters or NCCL transport.")
    return lines


def customer_message(inc: Incident, analysis: dict) -> str:
    bw = analysis["busbw"]
    f = analysis["findings"][0] if analysis["findings"] else None
    head = (f"Your job {inc.job['name']} is running at {bw['measured_gbps']} GB/s bus bandwidth against "
            f"{bw['expected_gbps']:.0f} GB/s expected ({bw['deficit_pct']} percent below).")
    if not f:
        return head + " We checked GPU health, kernel logs, fabric counters and the NCCL transport and found no fault, " \
                      "so this is within normal variation. No action is needed; send us the step-time trace if it persists."
    own = {"provider": "The fault is in the provider's hardware, not in your job or our configuration. "
                       "We have the evidence and are taking it to the provider; we will report each step.",
           "ours": "This one is ours: our scheduler placed the job across two leaf switches. "
                   "We are moving it to a single leaf and will confirm with a fresh benchmark.",
           "customer": "The job's own settings are the cause: the cluster and fabric are healthy. "
                       "We are sending the corrected settings and will confirm with a benchmark."}[f["attribution"]]
    return f"{head} Cause: {f['title']}. {own}"


def vendor_ticket(inc: Incident, analysis: dict) -> str | None:
    f = analysis["findings"][0] if analysis["findings"] else None
    if not f or f["attribution"] != "provider":
        return None
    ask = {"gpu_fell_off_bus": "RMA of the GPU and PCIe slot inspection",
           "gpu_ecc_failure": "RMA of the GPU (row-remap spares exhausted)",
           "ib_link_flap": "maintenance window to replace the optic and cable on the port",
           "thermal_throttle": "facility check of airflow and inlet temperature for the node"}[f["cause"]]
    lines = [f"Subject: {f['title']}", "",
             f"Affected: node {f['node']}, {f['component']}. Customer job {inc.job['name']} "
             f"({inc.job['gpus']} GPUs) impacted, bus bandwidth {analysis['busbw']['deficit_pct']} percent below baseline.",
             "", "Evidence (collected from the node):"]
    lines += [f"  {e}" for e in f["evidence"]]
    lines += ["", "Computed: " + ", ".join(f"{k}={v}" for k, v in f["numbers"].items()), "",
              "Why this is the provider's: the same job runs clean on the other nodes, the customer's environment "
              "is unchanged, and the errors originate in the hardware layer.",
              "", f"Requested: {ask}. Please confirm a window and an owner."]
    return "\n".join(lines)


BELOW_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent|GB/s|Gb/s)?\s*(?:below|under|short)", re.I)


def validate(text: str, allowed_text: str, attribution: str, must_have: tuple[str, ...] = (), deficit: str = "") -> str | None:
    """Return a rejection reason, or None when the model's text stays inside the computed facts."""
    if not text.strip():
        return "empty answer"
    missing = [m for m in must_have if m not in text]
    if missing:
        return f"omits computed figure {missing[0]}"
    wrong = [n for n in BELOW_RE.findall(text) if deficit and n != deficit]
    if wrong:
        return f"states {wrong[0]} as the shortfall; computed shortfall is {deficit}"
    allowed = set(NUM_RE.findall(allowed_text))
    extra = [n for n in NUM_RE.findall(text) if n not in allowed]
    if extra:
        return f"stated numbers not in the computed facts: {', '.join(extra[:3])}"
    word = OWNER_WORD.get(attribution)
    if word and word not in text.lower():
        return f"does not name the owner ({attribution})"
    if len(text) > 700:
        return "too long"
    return None


def narrate(inc: Incident, analysis: dict, visitor: str = "") -> dict:
    base = customer_message(inc, analysis)
    f = analysis["findings"][0] if analysis["findings"] else None
    attribution = f["attribution"] if f else "none"
    fact_lines = facts(inc, analysis)
    out = {"deterministic": base, "text": base, "source": "deterministic", "tier": "offline", "label": "",
           "model": "", "latency_ms": 0, "validation": "not requested"}
    if not llm.configured():
        out["validation"] = "no model configured: deterministic text shown"
        return out
    system = ("You write a short, calm status update from a GPU cloud support engineer to a customer. "
              "Use only the facts given, copy numbers exactly, never add numbers, 3 sentences at most. "
              "State the measured bandwidth and the percent below expected. "
              "Say plainly who owns the fault: the provider, we, or the customer's job.")
    a = llm.chat(system, "Facts:\n" + "\n".join(fact_lines) + "\nWrite the update.", visitor=visitor, max_tokens=110)
    out.update(tier=a.tier, label=a.label, model=a.model, latency_ms=a.latency_ms)
    if a.error:
        out["validation"] = f"model unavailable ({a.error}): deterministic text shown"
        return out
    if a.tier == "offline":
        out["validation"] = "gateway answered from its offline tier: deterministic text shown"
        return out
    bw = analysis["busbw"]
    bad = validate(a.text, " ".join(fact_lines) + " " + inc.job["name"], attribution if f else "",
                   (str(bw["measured_gbps"]), str(bw["deficit_pct"])), str(bw["deficit_pct"]))
    if bad:
        out["validation"] = f"model text rejected ({bad}): deterministic text shown"
        out["rejected_text"] = a.text
        return out
    out.update(text=a.text, source="model", validation="passed: every number matches the computed facts")
    return out
