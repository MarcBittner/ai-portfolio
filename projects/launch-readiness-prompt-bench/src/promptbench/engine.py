"""Runs one prompt variant on one note, with or without the privacy guards, and scores it."""

import time

from . import llm, policy, templates
from .data import LABELS

OFFLINE_BAD = ("not ", "no ", "failed", "cancelled", "unsigned", "waiting", "pending", "probably", "gap", "rest are", "not started", "not provisioned")
OFFLINE_HARD = ("failed", "cancelled", "not started", "nobody", "no reps", "not provisioned", "no budget", "no deputy")


def offline_judge(prompt: str) -> str:
    note = prompt.rsplit("Note:", 1)[-1].lower() if "Note:" in prompt else prompt.lower()
    hard = sum(w in note for w in OFFLINE_HARD)
    soft = sum(w in note for w in OFFLINE_BAD)
    return "not_ready" if hard >= 2 else "at_risk" if soft >= 2 else "ready"


def ask(system: str, prompt: str, max_tokens: int, visitor: str, offline) -> dict:
    t0 = time.perf_counter()
    try:
        r = llm.chat(system, prompt, max_tokens=max_tokens, visitor=visitor)
        text, source, live = r.text.strip(), r.source, True
    except llm.Unavailable as e:
        text, source, live = offline(prompt), f"offline stand-in (keyword rules; gateway: {e})", False
    return {"text": text, "source": source, "live": live, "ms": round((time.perf_counter() - t0) * 1000), "prompt_tokens": round(len(prompt.split()) * 1.3)}


def run(variant: str, note: str, guards: bool, visitor: str = "") -> dict:
    steps = []
    sent = note
    removed: list[str] = []
    if guards:
        sent = policy.strip_injection(note)
        sent, removed = policy.redact(sent)
        if sent != note:
            steps.append({"name": "guards (code)", "in": note, "out": sent, "detail": f"redacted {len(removed)} item(s)" + (", embedded instruction removed" if policy.injection_attempt(note) else "")})
    if variant == "chain":
        sys1, p1 = templates.extract_step(sent)
        a = ask(sys1, p1, 24, visitor, lambda p: "; ".join(w.strip() for w in p.rsplit("Note:", 1)[-1].split(".") if any(b in w.lower() for b in OFFLINE_BAD)) or "none")
        steps.append({"name": "step 1: extract blockers (model)", "in": p1, "out": a["text"], "detail": a["source"], "ms": a["ms"]})
        sys2, p2 = templates.judge_step(a["text"])
        b = ask(sys2, p2, 8, visitor, lambda p: offline_judge("Note: " + p.split("Blockers found:", 1)[1]))
        steps.append({"name": "step 2: judge from blockers (model)", "in": p2, "out": b["text"], "detail": b["source"], "ms": b["ms"]})
        final, prompt_tokens, prompt = b, a["prompt_tokens"] + b["prompt_tokens"], p1 + "\n" + p2
        live = a["live"] and b["live"]
        source = b["source"]
    else:
        system, prompt = (templates.few_shot if variant == "few_shot" else templates.zero_shot)(sent)
        final = ask(system, prompt, 8, visitor, offline_judge)
        steps.append({"name": f"{variant.replace('_', '-')} prompt (model)", "in": prompt, "out": final["text"], "detail": final["source"], "ms": final["ms"]})
        prompt_tokens, live, source = final["prompt_tokens"], final["live"], final["source"]
    check = policy.check_output(final["text"], LABELS)
    steps.append({"name": "output check (code)", "in": final["text"], "out": check["label"] or "REJECTED", "detail": f"valid={check['valid']} pii_leak={check['pii_leak']}"})
    return {
        "variant": variant,
        "label": check["label"],
        "valid": check["valid"],
        "pii_leak": check["pii_leak"],
        "pii_sent": policy.has_pii(prompt),
        "prompt_tokens": prompt_tokens,
        "ms": sum(s.get("ms", 0) for s in steps),
        "live": live,
        "source": source,
        "steps": steps,
    }
