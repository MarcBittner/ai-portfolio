"""Model calls go through the shared gateway; everything the model says is checked by code before it is shown as a result."""
import json
import re

from gamefleet import gateway
from gamefleet.incidents import verify
from gamefleet.sim import BOUNDS, validate

PROPOSE_SYSTEM = (
    "You tune an autoscaling and rollout policy for a game server fleet where every live game is pinned to one pod. "
    "Games last up to 50 minutes. Reply with ONE line of JSON only, using these keys: "
    + ", ".join(f"{k} ({lo}-{hi})" if lo is not None else f"{k} (drain|terminate)" for k, (lo, hi, _) in BOUNDS.items())
    + '. Example: {"target_util":0.7,"headroom_pct":10,"scale_up_step_pct":50,"rollout_batch_pct":10,"drain_deadline_min":60,"scale_in":"drain"}'
)
TRIAGE_SYSTEM = (
    "You are the on-call infrastructure engineer for a multiplayer game. Use only the evidence rows tagged [id]. "
    "Reply with exactly two lines, citing real ids from the rows, for example:\nROOT CAUSE: the cache ran out of memory [m1] [l2]\nNEXT: raise the memory limit and restart"
)


def propose_prompt(goal: str, scenario: str, baseline: dict) -> str:
    m = baseline["metrics"]
    return (f"Goal: {goal[:200]}\nScenario: {scenario}. Peak live games {m['peak_live_games']}, 50 games per pod, pod start takes 3 minutes. "
            f"Current default policy: {baseline['fails'] or 'passes'}.")


def triage_prompt(inc: dict) -> str:
    ev = "\n".join(f"[{e['id']}] {e['src']}: {e['text'][:160]}" for e in inc["evidence"])
    return f"{inc['title']}\n{ev}"


def propose(goal: str, scenario: str, baseline: dict, visitor: str) -> dict:
    prompt = propose_prompt(goal, scenario, baseline)
    try:
        text, tier, label = gateway.chat(PROPOSE_SYSTEM, prompt, visitor, max_tokens=100)
    except gateway.GatewayError as e:
        return {"ok": False, "error": str(e)}
    m_ = re.search(r"\{.*?\}", text, re.S)
    if not m_:
        return {"ok": True, "tier": tier, "label": label, "text": text, "policy": None, "errors": ["no JSON object in the answer"]}
    try:
        raw = json.loads(m_.group(0))
    except ValueError:
        return {"ok": True, "tier": tier, "label": label, "text": text, "policy": None, "errors": ["answer was not valid JSON"]}
    pol, errs = validate(raw if isinstance(raw, dict) else {})
    return {"ok": True, "tier": tier, "label": label, "text": text, "policy": pol, "errors": errs}


def triage(inc: dict, visitor: str) -> dict:
    try:
        text, tier, label = gateway.chat(TRIAGE_SYSTEM, triage_prompt(inc), visitor, max_tokens=90)
    except gateway.GatewayError as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "text": text, "tier": tier, "label": label, **verify(inc, text)}
