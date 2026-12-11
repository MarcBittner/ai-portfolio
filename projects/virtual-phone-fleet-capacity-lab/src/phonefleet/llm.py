"""Model calls go through the shared gateway; code validates every answer before it is shown as a result."""
import json
import re

from phonefleet import capacity, gateway, sim

PLAN_SYSTEM = (
    "You size a virtual phone cloud that streams only pixels to users: East bare-metal hosts, West VM hosts, GPU hosts for approved AI workspaces, a warm pool percentage and an admission queue cap. "
    "Reply with ONE line of JSON only, keys: "
    + ", ".join(f"{k} ({lo}-{hi})" for k, (lo, hi) in sim.BOUNDS.items())
    + '. Example: {"east_hosts":10,"west_hosts":12,"ai_hosts":20,"warm_pct":30,"queue_cap":40}'
)
MEMO_SYSTEM = (
    "You are the infrastructure lead writing a three line scaling memo. Use only the findings tagged [F#]. "
    "Write exactly 3 lines. Each line is one sentence that copies the finding's numbers exactly and ends with its tag, like: pool x breaches in 2 months [F1]"
)


def propose(scenario: str, baseline: dict, visitor: str) -> dict:
    sc = sim.SCENARIOS[scenario]
    rows = "; ".join(f"{p['pool']} p95 wait {p['p95_wait_s']:g}s, {p['failed_pct']:g}% failed" for p in baseline["pools"])
    prompt = (f"Scenario: {sc['text']} Slots per host: East 8, West 6, AI 2. Current plan {baseline['plan']} gives: {rows}. "
              "Targets: p95 wait under 30s, under 1% failed. Propose a plan.")
    try:
        text, tier, label = gateway.chat(PLAN_SYSTEM, prompt, visitor, max_tokens=90)
    except gateway.GatewayError as e:
        return {"ok": False, "error": str(e)}
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        return {"ok": True, "tier": tier, "label": label, "text": text, "plan": None, "errors": ["no JSON object in the answer"]}
    try:
        raw = json.loads(m.group(0))
    except ValueError:
        return {"ok": True, "tier": tier, "label": label, "text": text, "plan": None, "errors": ["answer was not valid JSON"]}
    plan, errs = sim.validate(raw if isinstance(raw, dict) else {})
    return {"ok": True, "tier": tier, "label": label, "text": text, "plan": plan, "errors": errs}


def memo(fs: list[dict], visitor: str) -> dict:
    ev = "\n".join(f"[{f['id']}] {f['text']}" for f in fs[:6])
    try:
        text, tier, label = gateway.chat(MEMO_SYSTEM, ev, visitor, max_tokens=170)
    except gateway.GatewayError as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "text": text, "tier": tier, "label": label, **capacity.verify_memo(text, fs)}
