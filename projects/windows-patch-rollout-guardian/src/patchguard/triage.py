"""Failure clusters, a runbook catalog with retry limits, and a guard on model-written incident updates."""

import re
from collections import defaultdict

from patchguard import gateway
from patchguard.fleet import ERRORS, STALE_HOURS, Device

ACTIONS = {
    "free-disk": {"text": "clear update caches and temp files, then retry", "codes": ["0x800f0922"]},
    "resize-winre": {"text": "grow the recovery partition with the signed script, then retry", "codes": ["0x80070643"]},
    "dism-restorehealth": {"text": "repair the component store from the update source, then retry", "codes": ["0x800f081f"]},
    "schedule-reboot-window": {"text": "offer a restart in the user's next maintenance window", "codes": ["reboot-pending"]},
    "reinstall-agent": {"text": "redeploy the endpoint agent and re-check status", "codes": ["agent-silent"]},
}
CAUSES = {
    "reboot-pending": "restart has been pending for over two weeks",
    "agent-silent": "endpoint agent has not reported for over three days",
}
RETRY = {"max_retries": 2, "backoff_hours": [1, 24], "batch_cap_pct": 10, "then": "escalate to a ticket, no third attempt"}


def clusters(fleet: list[Device]) -> list[dict]:
    groups: dict[str, list[Device]] = defaultdict(list)
    for d in fleet:
        if d.agent_seen_hours > STALE_HOURS:
            groups["agent-silent"].append(d)
        elif d.error:
            groups[d.error].append(d)
        elif d.reboot_pending:
            groups["reboot-pending"].append(d)
    out = []
    for code, devs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        action = next(a for a, v in ACTIONS.items() if code in v["codes"])
        out.append(
            {
                "id": code, "cause": CAUSES.get(code) or ERRORS[code],
                "count": len(devs), "devices": [d.id for d in devs], "rings": sorted({d.ring for d in devs}),
                "action": action, "action_text": ACTIONS[action]["text"],
                "batch": max(1, round(len(devs) * RETRY["batch_cap_pct"] / 100)),
            }
        )
    return out


def offline_update(c: dict) -> str:
    return (
        f"{c['count']} devices are affected by {c['id']}: {c['cause']}. "
        f"Plan: {c['action_text']}, in batches of {c['batch']}, at most {RETRY['max_retries']} retries "
        f"({RETRY['backoff_hours'][0]}h then {RETRY['backoff_hours'][1]}h), then escalate.\nACTION: {c['action']}"
    )


def guard(text: str, c: dict) -> list[str]:
    """Return the reasons a drafted update must be rejected; empty means acceptable."""
    reasons = []
    ids = set(re.findall(r"WS-\d{4}", text))
    if ids - set(c["devices"]):
        reasons.append(f"names devices outside this cluster: {sorted(ids - set(c['devices']))[:3]}")
    codes = set(re.findall(r"0x[0-9a-fA-F]{8}", text))
    if codes - ({c["id"]} if c["id"].startswith("0x") else set()):
        reasons.append(f"cites an error code that is not this cluster's: {sorted(codes)}")
    m = re.findall(r"^ACTION:\s*([a-z-]+)\s*$", text, re.M)
    if len(m) != 1 or m[0] != c["action"]:
        reasons.append(f"action must be exactly the catalog action '{c['action']}'")
    body = re.sub(r"ACTION:.*", "", text)
    body = re.sub(r"WS-\d{4}|0x[0-9a-fA-F]{8}", "", body)
    allowed = {c["count"], c["batch"], RETRY["max_retries"], *RETRY["backoff_hours"], RETRY["batch_cap_pct"]}
    stray = {int(n) for n in re.findall(r"\d+", body)} - allowed
    if stray:
        reasons.append(f"states numbers the data does not support: {sorted(stray)}")
    return reasons


SYSTEM = "You are an endpoint engineer writing a short incident update. Use only the facts given."


def narrative(c: dict, engine: str, visitor: str = "") -> dict:
    base = {"cluster": c["id"], "devices": c["count"]}
    if engine == "llm":
        prompt = (
            f"Facts: {c['count']} Windows devices failed with {c['id']} ({c['cause']}). "
            f"Fix: {c['action_text']}. Batch size {c['batch']}, at most {RETRY['max_retries']} retries.\n"
            f"Write two sentences, then a last line exactly 'ACTION: {c['action']}'."
        )
        try:
            text, tier, label = gateway.chat(SYSTEM, prompt, visitor, max_tokens=110)
            problems = guard(text.strip(), c)
            if not problems:
                return {**base, "text": text.strip(), "source": "model", "tier": tier, "label": label, "rejected": []}
            return {**base, "text": offline_update(c), "source": "offline", "tier": tier, "label": label,
                    "rejected": problems}
        except gateway.GatewayError as e:
            return {**base, "text": offline_update(c), "source": "offline", "tier": "offline", "label": "",
                    "rejected": [f"model unavailable ({e})"]}
    return {**base, "text": offline_update(c), "source": "offline", "tier": "offline", "label": "", "rejected": []}
