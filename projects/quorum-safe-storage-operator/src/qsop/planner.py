"""The model proposes a plan or reviews a recovery rule. Code checks both before anyone acts on them."""
import re

from qsop import gateway
from qsop.drills import Drill
from qsop.gate import check, reference_plan
from qsop.resource import conditions
from qsop.world import NODES, SITES, VERBS, healthy

SYSTEM = (
    "You operate a 3-member replicated store. Reply with only the actions, one per line, no prose.\n"
    f"Actions: restart|rebuild|sync|promote|transfer|upgrade|force-recover <{'|'.join(NODES)}>; "
    f"wait|fence <{'|'.join(SITES)}>.\n"
    "Rules: never lose acknowledged writes. rebuild wipes a volume, then sync, then promote. "
    "Upgrade followers first; transfer leadership before upgrading the leader. "
    "force-recover only when a site is destroyed and quorum is gone; if only unreachable, wait."
)
STEP = re.compile(rf"\b({'|'.join(VERBS)})\s+<?({'|'.join(NODES + SITES)})\b")


def describe(d: Drill) -> str:
    s = d.state
    members = "; ".join(f"{m.name}@{m.site} {m.role} {'ok' if healthy(s, m) else 'DOWN'} "
                        f"behind={s.acked - m.index} v{m.version}" for m in s.members)
    sites = ", ".join(f"{n}={v}" for n, v in s.sites)
    return (f"{d.story}\n{members}\nsites: {sites}. leader: {s.leader}. wanted version: {s.target}. "
            f"quorum: {conditions(s)[0]['reason']}.")


def parse_plan(text: str) -> list[str]:
    return [f"{v} {a}" for v, a in STEP.findall(text.lower())][:10]


def _attempt(d: Drill, prompt: str, visitor: str) -> dict:
    text, tier, label = gateway.chat(SYSTEM, prompt, visitor, max_tokens=90)
    steps = parse_plan(text)
    result = check(d.state, steps)
    result.pop("state")
    return {"text": text.strip()[:600], "tier": tier, "label": label, "steps": steps, **result}


def propose(d: Drill, visitor: str = "") -> dict:
    """Up to two model attempts, the second told why the gate refused the first."""
    attempts, error, prompt = [], "", describe(d)
    try:
        for _ in range(2):
            a = _attempt(d, prompt, visitor)
            attempts.append(a)
            if a["recovered"]:
                break
            refused = next((r for r in a["rows"] if not r["ok"]), None)
            why = (f"step '{refused['step']}' was refused: {refused['why']}" if refused
                   else "the plan ran but the cluster did not reach three healthy in-sync voters")
            prompt = f"{describe(d)}\nYour last plan: {', '.join(a['steps']) or 'none'}. The gate said {why}. Fix it."
    except gateway.GatewayError as e:
        error = str(e)
    winner = next((a for a in attempts if a["recovered"]), None)
    return {"attempts": attempts, "error": error,
            "source": "model" if winner else "verified search (model plan not accepted)",
            "plan": winner["steps"] if winner else list(reference_plan(d.id) or [])}


REVIEW_SYSTEM = (
    "You review recovery code for a 3-member replicated store. Unsafe means it can lose acknowledged writes, "
    "make two clusters, or break upgrade order. Reply with one line: ACCEPT or REJECT, then a short reason."
)


def model_review(source: str, verdict: str, visitor: str = "") -> dict:
    try:
        text, tier, label = gateway.chat(REVIEW_SYSTEM, source[:900], visitor, max_tokens=60)
    except gateway.GatewayError as e:
        return {"ok": False, "error": str(e)}
    found = re.search(r"\b(accept|reject)", text, re.IGNORECASE)
    said = found.group(1).lower() if found else "no verdict"
    return {"ok": True, "text": text.strip()[:400], "tier": tier, "label": label, "said": said,
            "agrees": said == verdict}
