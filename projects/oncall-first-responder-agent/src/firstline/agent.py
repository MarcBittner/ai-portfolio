"""The investigation loop. A model may suggest the next experiment and write the summary;
scores, proof, severity, rollback permission and cost are decided here."""
import math
import re

from firstline import gateway
from firstline.incidents import CAUSES, EXPERIMENTS, TEAM_HISTORY, Incident

PROOF = 5      # support the leader needs
MARGIN = 3     # and its lead over the runner-up
MAX_STEPS = 6

LEVELS = ["L0 observe", "L1 propose", "L2 act with approval", "L3 act alone"]


def trust(team: str) -> dict:
    """Autonomy is earned from replayed pages, and any wrong rollback drops it to propose-only."""
    pages, right, wrong_rollbacks = TEAM_HISTORY.get(team, (0, 0, 0))
    precision = right / pages if pages else 0.0
    # Wilson 95% lower bound, so a short perfect record cannot unlock autonomy.
    z = 1.96
    low = 0.0
    if pages:
        low = (precision + z * z / (2 * pages) - z * math.sqrt(precision * (1 - precision) / pages + z * z / (4 * pages * pages))) / (1 + z * z / pages)
    if wrong_rollbacks:
        level, why = 1, "a wrong rollback is on record"
    elif low >= 0.82:
        level, why = 3, "lower bound is at least 82%"
    elif low >= 0.70:
        level, why = 2, "lower bound is at least 70%"
    elif pages >= 10:
        level, why = 1, "lower bound is under 70%"
    else:
        level, why = 0, "fewer than 10 replayed pages"
    return {"team": team, "pages": pages, "confirmed": right, "precision": round(precision, 3),
            "lower_bound": round(low, 3), "level": level, "level_name": LEVELS[level], "why": why}


def scores(findings: list[dict]) -> dict[str, int]:
    s = {c: 0 for c in CAUSES}
    for f in findings:
        for cause, w in f["weights"].items():
            s[cause] += w
    return s


def proven(s: dict[str, int]) -> str | None:
    (top, a), (_, b) = sorted(s.items(), key=lambda kv: -kv[1])[:2]
    return top if a >= PROOF and a - b >= MARGIN else None


def planner_pick(s: dict[str, int], done: set[str]) -> str | None:
    """Cheapest evidence about the causes still open, weighted toward the current leader."""
    def value(name):
        _, cost, speaks = EXPERIMENTS[name]
        return sum(1 + max(s[c], 0) for c in speaks if s[c] > -3) / cost

    left = [n for n in EXPERIMENTS if n not in done and value(n) > 0]
    return max(left, key=value) if left else None


def model_pick(inc: Incident, findings: list[dict], done: set[str], visitor: str) -> tuple[str | None, dict]:
    left = [n for n in EXPERIMENTS if n not in done]
    prompt = f"Alert: {inc.alert}\n" + "".join(f"Seen: {f['text']}\n" for f in findings) + "Options:\n" + "".join(
        f"{n}: {EXPERIMENTS[n][0]}\n" for n in left)
    try:
        text, tier, label = gateway.chat("You are an on-call engineer. Reply with only the name of the single most useful next check.", prompt, visitor, max_tokens=8)
    except gateway.GatewayError as e:
        return None, {"ok": False, "error": str(e)}
    found = [n for n in left if re.search(rf"\b{n}\b", text)]
    return (found[0] if len(found) == 1 else None), {"ok": True, "tier": tier, "label": label, "text": text.strip()[:80]}


def investigate(inc: Incident, visitor: str = "", use_model: bool = False) -> dict:
    findings, done, model_calls, tokens = [], set(), [], 0
    cause = None
    while len(findings) < MAX_STEPS and not cause:
        s = scores(findings)
        pick, by = None, "planner"
        # One model-chosen step per page keeps a visitor inside the shared gateway's rate limit.
        if use_model and len(findings) == 1:
            pick, info = model_pick(inc, findings, done, visitor)
            if pick:
                by = "model"
            elif info["ok"]:
                info["rejected"] = "reply did not name exactly one open experiment; planner chose"
            model_calls.append({"purpose": "choose experiment", **info})
            tokens += 220 if info["ok"] else 0
        pick = pick or planner_pick(s, done)
        if not pick:
            break
        done.add(pick)
        text, weights = inc.results[pick]
        findings.append({"id": f"e{len(findings) + 1}", "experiment": pick, "title": EXPERIMENTS[pick][0],
                         "cost_s": EXPERIMENTS[pick][1], "chosen_by": by, "text": text, "weights": weights})
        cause = proven(scores(findings))
    return {"findings": findings, "scores": scores(findings), "cause": cause, "model_calls": model_calls, "tokens": tokens}


def severity(inc: Incident, cause: str | None) -> dict:
    if cause and inc.customer_error_pct >= 5:
        return {"from": inc.severity, "to": "SEV2", "escalated": True,
                "why": f"proven cause and {inc.customer_error_pct}% of customer requests failing (rule: 5%)"}
    why = "no proven cause" if not cause else f"{inc.customer_error_pct}% failing is under the 5% rule"
    return {"from": inc.severity, "to": inc.severity, "escalated": False, "why": why}


def remediation(inc: Incident, cause: str | None, level: int) -> dict:
    if cause != "bad_deploy" or not inc.deploy:
        step = {
            "dependency": "Page the owner of the dependency and enable upload retries with backoff.",
            "capacity": "Raise the worker replica limit and watch queue age.",
            "config": "Set the flag back to its previous percentage.",
        }.get(cause, "No action. Hand the evidence to the on-call engineer.")
        return {"action": "runbook step", "text": step, "status": "proposed" if cause else "none", "wake_human": True,
                "why": "only a rollback of a deploy the agent proved at fault can ever be automated"}
    text = f"Roll back {inc.service} from {inc.deploy}"
    if level >= 3:
        return {"action": "rollback", "text": text, "status": "executed (simulated)", "wake_human": False, "why": "team is at L3"}
    if level == 2:
        return {"action": "rollback", "text": text, "status": "awaiting approval", "wake_human": True, "why": "team is at L2"}
    return {"action": "rollback", "text": text, "status": "proposed", "wake_human": True, "why": f"team is at L{level}"}


def offline_rca(inc: Incident, run: dict) -> str:
    if not run["cause"]:
        return f"No root cause proven for: {inc.alert}. Checks run: {len(run['findings'])}. A human should look."
    cites = " ".join(f"[{f['id']}]" for f in run["findings"] if f["weights"].get(run["cause"], 0) > 0)
    return f"Root cause: {CAUSES[run['cause']]} {cites}."


def verify_rca(text: str, run: dict) -> tuple[bool, str]:
    cites = re.findall(r"\[(e\d+)\]", text)
    ids = {f["id"] for f in run["findings"]}
    support = {f["id"] for f in run["findings"] if f["weights"].get(run["cause"], 0) > 0}
    if not cites:
        return False, "no evidence cited"
    if set(cites) - ids:
        return False, "cited evidence that does not exist"
    if not set(cites) & support:
        return False, "cited nothing that supports the proven cause"
    return True, "every cited id exists and at least one supports the proven cause"


def write_rca(inc: Incident, run: dict, visitor: str, use_model: bool) -> dict:
    fallback = {"text": offline_rca(inc, run), "source": "template (no model)", "check": "built from the findings"}
    if not use_model or not run["cause"]:
        return fallback
    prompt = f"Alert: {inc.alert}\nProven cause: {CAUSES[run['cause']]}\n" + "".join(f"[{f['id']}] {f['text']}\n" for f in run["findings"])
    try:
        text, tier, label = gateway.chat("Write a two sentence root cause analysis. Cite evidence ids like [e1]. Use only the evidence.", prompt, visitor, max_tokens=90)
    except gateway.GatewayError as e:
        run["model_calls"].append({"purpose": "write analysis", "ok": False, "error": str(e)})
        return fallback
    ok, why = verify_rca(text, run)
    run["model_calls"].append({"purpose": "write analysis", "ok": True, "tier": tier, "label": label, "text": text[:80]})
    run["tokens"] += 350
    if not ok:
        return {**fallback, "check": f"model text rejected: {why}", "rejected_text": text}
    return {"text": text, "source": f"model ({tier}{': ' + label if label else ''})", "check": why}


def cost(run: dict, price_per_mtok: float, infra_per_min: float, human_per_wake: float, wake: bool) -> dict:
    seconds = sum(f["cost_s"] for f in run["findings"])
    tok = run["tokens"] / 1e6 * price_per_mtok
    infra = seconds / 60 * infra_per_min
    return {"tool_seconds": seconds, "tokens": run["tokens"], "token_usd": round(tok, 5), "infra_usd": round(infra, 5),
            "agent_usd": round(math.fsum([tok, infra]), 5), "human_usd": human_per_wake if wake else 0}


def respond(inc: Incident, visitor: str = "", use_model: bool = False, price_per_mtok: float = 3.0) -> dict:
    run = investigate(inc, visitor, use_model)
    t = trust(inc.team)
    rca = write_rca(inc, run, visitor, use_model)
    fix = remediation(inc, run["cause"], t["level"])
    return {"incident": {"id": inc.id, "team": inc.team, "service": inc.service, "alert": inc.alert},
            **run, "rca": rca, "severity": severity(inc, run["cause"]), "trust": t, "remediation": fix,
            "cost": cost(run, price_per_mtok, 0.02, 40.0, fix["wake_human"])}
