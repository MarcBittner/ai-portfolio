"""Code finds and sizes the problems; the model only words the explanation; code verifies it."""

from functools import lru_cache

from runnerfarm import analyse, model, plan, store, verify
from runnerfarm.farm import Farm, generate

DEMO_SEED = 7

CAUSE = {
    "LOW_CACHE_HIT": "jobs on this pool are not exporting image layers to the shared cache, "
                     "so every later job rebuilds instead of pulling",
    "QUEUE_SATURATION": "the pool does not have enough runners for the work queued on it",
    "NO_SPACE_ON_DEVICE": "the Docker data disk on these runners is full because nothing prunes old images",
    "MANIFEST_UNKNOWN": "the repository pins a base image digest that the registry no longer holds",
    "TLS_HANDSHAKE_FAILED": "this runner fails the TLS handshake with the internal registry, "
                            "which points to a stale certificate on the host",
}
CAUSE_WORD = {
    "LOW_CACHE_HIT": "cache|layer|rebuil",
    "QUEUE_SATURATION": "capacity|runners|queue",
    "NO_SPACE_ON_DEVICE": "space|disk|prune|full",
    "MANIFEST_UNKNOWN": "image|digest|registry",
    "TLS_HANDSHAKE_FAILED": "TLS|certificate|handshake",
}
BAD_MODEL_OUTPUT = "Roughly 99 jobs failed on bm-99 and about 7 hours of runner time were lost."


@lru_cache(maxsize=1)
def farm() -> Farm:
    return generate(DEMO_SEED)


def _whole_sentences(text: str) -> str:
    """The 60-token reply limit can cut mid-sentence; keep only complete sentences."""
    text = " ".join(text.split())
    if text[-1:] in ".!?" or ". " not in text:
        return text
    return text[: text.rindex(". ") + 1]


def facts(f: dict) -> str:
    head = f"{f['error']} on {f['attr'].replace('builder', 'runner')} {f['value']}. "
    if f["error"] == "LOW_CACHE_HIT":
        return (head + f"Cache hit rate {f['hit_pct']}% against {f['baseline_pct']}% on the other pools; "
                f"{f['builds']} jobs rebuilt layers the cache could serve, {f['wasted_minutes']} runner-minutes lost.")
    if f["error"] == "QUEUE_SATURATION":
        return (head + f"p95 queue wait {f['p95_wait']} min against a {analyse.SLO_WAIT_MIN} min target "
                f"and {f['baseline_p95']} min on the other pools; {f['builds']} of {f['exposed']} jobs waited "
                f"longer than the target across {len(f['builders'])} runners.")
    return (head + f"{f['builds']} of {f['exposed']} jobs failed on {len(f['builders'])} runner(s), "
            f"{f['wasted_minutes']} runner-minutes lost.")


def template(f: dict) -> str:
    return f"{facts(f)} Likely cause: {CAUSE[f['error']]}."


def prompt_facts(f: dict) -> str:
    return f"{facts(f)} Cause established by the analysis: {CAUSE[f['error']]}."


def _public(f: dict) -> dict:
    return {k: v for k, v in f.items() if not k.startswith("_")}


def _applied_fixes(fs: list[dict]) -> list[tuple[dict, list[str]]]:
    return [(f, store.PROPOSALS[pid]["scope"]) for f in fs for pid in (f"p:{f['id']}", f"p:{f['id']}:canary")
            if pid in store.APPLIED]


def analyze() -> dict:
    fm = farm()
    fs = analyse.findings(fm)
    out = []
    for f in fs:
        p = plan.propose(f, fm)
        p = store.register(p) if p else None
        canary = None
        if p and p["blast"]["blocked"]:
            canary = store.register(plan.canary(p, len(fm.builders)))
        out.append({**_public(f), "facts": facts(f), "proposal": p, "canary": canary})
    store.COUNTERS["analyses"] += 1
    return {"seed": fm.seed, "metrics": analyse.metrics(fm), "projected": analyse.metrics(fm, _applied_fixes(fs)),
            "findings": out, "transient_builds": analyse.transient(fm, fs)}


def handover() -> dict:
    a = analyze()
    m, p = a["metrics"], a["projected"]
    lines = [f"On-call handover. Last 24 h: {m['builds']} jobs on {m['builders']} runners, "
             f"{m['success_pct']}% succeeded, cache hit {m['cache_hit_pct']}%, p95 queue wait {m['p95_wait_min']} min "
             f"(target: {m['slo']}; {'met' if m['slo_met'] else 'NOT met'}).", ""]
    state = {"applied": [], "approved": [], "proposed": [], "rejected": []}
    for f in a["findings"]:
        for q in (f["proposal"], f["canary"]):
            if q:
                state[q["status"]].append((f, q))
    for name, head in (("applied", "Applied in simulation"), ("approved", "Approved, not yet applied"),
                       ("proposed", "Waiting for a decision"), ("rejected", "Rejected")):
        if state[name]:
            lines.append(head + ":")
            for f, q in state[name]:
                tag = " [blocked: over the blast-radius limit]" if q["blast"]["blocked"] else ""
                lines.append(f"- {f['error']} on {f['value']}: {q['title']}, {q['blast']['builders']} runner(s), "
                             f"{q['blast']['pct']}% of the farm{tag}")
            lines.append("")
    if p != m:
        lines.append(f"Projected after the applied changes: success {p['success_pct']}%, cache hit "
                     f"{p['cache_hit_pct']}%, p95 queue wait {p['p95_wait_min']} min.")
    lines.append(f"{a['transient_builds']} one-off failed job(s) were not treated as findings.")
    lines.append("Nothing here was changed on a real system.")
    store.audit("handover")
    return {"text": "\n".join(lines)}


def explain(fid: str, use_model: bool, simulate_bad: bool, visitor: str = "") -> dict | None:
    f = next((x for x in analyse.findings(farm()) if x["id"] == fid), None)
    if not f:
        return None
    out = {"finding": fid, "answer": template(f), "answer_source": "template", "tier": "none",
           "model_called": False, "verification": None}
    store.COUNTERS["explains"] += 1
    model_text = None
    if simulate_bad:
        model_text, out["tier"] = BAD_MODEL_OUTPUT, "simulated"
    elif use_model:
        out["model_called"] = True
        store.COUNTERS["model_calls"] += 1
        res = model.narrate(model.build_prompt(prompt_facts(f)), visitor)
        if res and "text" in res:
            model_text, out["tier"] = _whole_sentences(res["text"]), res["tier"]
            out["model"], out["tier_label"] = res["model"], res["label"]
        else:
            out["tier"] = "error"
            out["model_error"] = (res or {}).get("error", "no gateway configured")
            store.COUNTERS["model_errors"] += 1
    if model_text is not None:
        v = verify.check(model_text, prompt_facts(f), CAUSE_WORD[f["error"]])
        out["model_text"], out["verification"] = model_text, v
        if v["passed"] and out["tier"] != "offline":
            out["answer"], out["answer_source"] = model_text, "model"
        else:
            store.COUNTERS["verifier_overrides"] += 1
    store.audit("explain", finding=fid, source=out["answer_source"], tier=out["tier"])
    return out
