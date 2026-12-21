import hashlib
import math
import random

from .data import CHECKLIST_LABELS, EXPERIMENTS, IDEAS, QUESTS


def bucket(user: str, experiment: str) -> str:
    h = int(hashlib.sha256(f"{experiment}:{user}".encode()).hexdigest()[:8], 16)
    return "treatment" if h % 2 else "control"


def required_n(p: float, lift: float) -> int:
    return math.ceil(2 * (1.96 + 0.84) ** 2 * p * (1 - p) / lift**2)


def z_test(x1: int, n1: int, x2: int, n2: int) -> tuple[float, float]:
    p = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2)) or 1e-9
    z = (x2 / n2 - x1 / n1) / se
    return z, math.erfc(abs(z) / math.sqrt(2))


def _draw(rng: random.Random, n: int, rate: float) -> int:
    return sum(rng.random() < rate for _ in range(n))


def checklist(experiment_id: str) -> dict:
    e = EXPERIMENTS[experiment_id]
    items = [{"key": k, "label": CHECKLIST_LABELS[k], "ok": ok} for k, ok in e["checklist"].items()]
    return {"experiment": experiment_id, "items": items, "ready": all(i["ok"] for i in items)}


def readout(experiment_id: str, n_per_arm: int = 2000, seed: int = 7) -> dict:
    e = EXPERIMENTS[experiment_id]
    rng = random.Random(f"{experiment_id}:{seed}")
    c, t = e["control"], e["treatment"]
    xc, xt = _draw(rng, n_per_arm, c["rate"]), _draw(rng, n_per_arm, t["rate"])
    oc, ot = _draw(rng, n_per_arm, c["optout"]), _draw(rng, n_per_arm, t["optout"])
    z, p = z_test(xc, n_per_arm, xt, n_per_arm)
    gz, gp = z_test(oc, n_per_arm, ot, n_per_arm)
    lift = xt / n_per_arm - xc / n_per_arm
    guard_worse = gz > 0 and gp < 0.05
    need = required_n(c["rate"], e["min_lift"])
    ck = checklist(experiment_id)
    if guard_worse:
        decision, why = "Stop", "The guardrail got worse by a significant margin; the gain is not worth it."
    elif not ck["ready"]:
        decision, why = "Hold", "The launch checklist has open items; fix them before any call."
    elif n_per_arm < need:
        decision, why = "Keep running", f"Underpowered: {n_per_arm} per arm, {need} needed to see a {e['min_lift']:.0%} lift."
    elif p < 0.05 and lift >= e["min_lift"]:
        decision, why = "Ship", "Significant lift above the minimum, guardrail unharmed."
    else:
        decision, why = "Drop", "Enough users and no lift worth shipping."
    return {
        "experiment": experiment_id, "name": e["name"], "metric": e["metric"], "guardrail": e["guardrail"], "n_per_arm": n_per_arm, "required_n": need,
        "control": {"label": c["label"], "rate": xc / n_per_arm, "guardrail_rate": oc / n_per_arm},
        "treatment": {"label": t["label"], "rate": xt / n_per_arm, "guardrail_rate": ot / n_per_arm},
        "lift": lift, "p_value": p, "guardrail_p": gp, "guardrail_worse": guard_worse, "checklist_ready": ck["ready"], "decision": decision, "why": why,
    }


def ranked_ideas() -> list[dict]:
    out = [{**i, "score": round(i["impact"] * i["confidence"] / i["effort"], 1)} for i in IDEAS]
    return sorted(out, key=lambda i: (-i["score"], i["id"]))


class Pets:
    def __init__(self) -> None:
        self.seen: set[str] = set()
        self.state: dict[str, dict] = {}

    def event(self, event_id: str, user: str, quest: str) -> dict:
        pet = self.state.setdefault(user, {"user": user, "energy": 20, "done": []})
        if event_id in self.seen:
            return {"duplicate": True, "pet": pet}
        self.seen.add(event_id)
        pet["energy"] = min(100, pet["energy"] + QUESTS[quest])
        pet["done"].append(quest)
        return {"duplicate": False, "pet": pet}
