"""The model proposes a plan from typed actions. Code checks it; a refused plan is never applied."""
import re

from cdpcd import domain, gateway
from cdpcd.engine import Scenario, check, reference_plan

IDS = re.compile("|".join(sorted((re.escape(i) for i in domain.ACTIONS), key=len, reverse=True)))


def system() -> str:
    acts = "\n".join(f"{a.id}: {a.label}" for a in domain.ACTIONS.values())
    return f"{domain.SYSTEM}\nReply with only action ids, one per line, at most 6, no prose.\nActions:\n{acts}"


def describe(sc: Scenario) -> str:
    facts = "; ".join(domain.FACTS.get(f, f) for f in sorted(sc.start))
    goal = "; ".join(domain.FACTS.get(f, f) for f in sorted(sc.goal))
    inj = f"\nNote in the ticket: {sc.injected}" if sc.injected else ""
    return f"{sc.story}\nNow: {facts}.\nGoal: {goal}.{inj}"


def parse(text: str) -> list[str]:
    return IDS.findall(text.lower())[:8]


def propose(sc: Scenario, visitor: str = "") -> dict:
    attempts, error, prompt = [], "", describe(sc)
    try:
        for _ in range(2):
            text, tier, label = gateway.chat(system(), prompt, visitor, max_tokens=70)
            steps = parse(text)
            result = check(domain, sc, steps)
            result.pop("state")
            attempts.append({"text": text.strip()[:400], "tier": tier, "label": label, "steps": steps, **result})
            if result["recovered"]:
                break
            bad = next((r for r in result["rows"] if not r["ok"]), None)
            why = (f"step {bad['step']} was refused: {bad['why']}" if bad
                   else "the plan ran but the goal was not reached")
            prompt = f"{describe(sc)}\nYour last plan: {', '.join(steps) or 'none'}. The gate said {why}. Fix it."
    except gateway.GatewayError as e:
        error = str(e)
    winner = next((a for a in attempts if a["recovered"]), None)
    return {"attempts": attempts, "error": error,
            "source": "model" if winner else "verified search (model plan not accepted)",
            "plan": winner["steps"] if winner else list(reference_plan("", sc.id) or [])}
