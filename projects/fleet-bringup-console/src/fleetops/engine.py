"""Code finds and sizes the problems; the model only words the explanation; code verifies it."""

from functools import lru_cache

from fleetops import analyse, model, plan, store, verify
from fleetops.fleet import Fleet, generate

DEMO_SEED = 7
BAD_MODEL_OUTPUT = "Roughly 99 servers are affected on r99 and about 7 hours were lost."

CAUSE = {
    "REDFISH_SCHEMA_MISMATCH": "the BMC firmware is older than the validator supports",
    "DHCP_TIMEOUT": "the rack's switch ports do not carry the provisioning VLAN, so PXE never gets an address",
    "IMAGE_CHECKSUM_MISMATCH": "the published image does not match its manifest",
    "ECC_UNCORRECTABLE": "a failing memory module; retrying cannot fix hardware",
    "SLOW_BURNIN": "the full-memtest burn-in profile takes far longer than the standard one",
}


CAUSE_WORD = {
    "REDFISH_SCHEMA_MISMATCH": "firmware|BMC",
    "DHCP_TIMEOUT": "VLAN",
    "IMAGE_CHECKSUM_MISMATCH": "image|checksum",
    "ECC_UNCORRECTABLE": "memory|ECC|DIMM|hardware",
    "SLOW_BURNIN": "burn-in|memtest|profile",
}


@lru_cache(maxsize=1)
def fleet() -> Fleet:
    return generate(DEMO_SEED)


def _whole_sentences(text: str) -> str:
    """The 60-token reply limit can cut mid-sentence; keep only complete sentences."""
    text = " ".join(text.split())
    if text[-1:] in ".!?" or ". " not in text:
        return text
    return text[: text.rindex(". ") + 1]


def facts(f: dict) -> str:
    extra = (f" Median burn-in {f['median_min']} min against {f['baseline_min']} min on the standard profile."
             if f["error"] == "SLOW_BURNIN" else "")
    return (f"{f['error']} at stage {f['stage']}. {len(f['servers'])} of {f['exposed']} servers with "
            f"{f['attr']}={f['value']} are affected, {f['attempts']} attempts, "
            f"{f['wasted_minutes']} minutes lost.{extra}")


def template(f: dict) -> str:
    return f"{facts(f)} Likely cause: {CAUSE[f['error']]}."


def prompt_facts(f: dict) -> str:
    return f"{facts(f)} Cause established by the analysis: {CAUSE[f['error']]}."


def analyze() -> dict:
    fl = fleet()
    fs = analyse.findings(fl)
    out = []
    fixed: set[str] = set()
    for f in fs:
        p = plan.propose(f, fl)
        p = store.register(p) if p else None
        canary = None
        if p and p["blast"]["blocked"]:
            canary = store.register(plan.canary(p, len(fl.servers)))
        for q in (p, canary):
            if q and q["id"] in store.APPLIED:
                fixed |= set(q["scope"]) & set(f["servers"])
        out.append({**f, "facts": facts(f), "proposal": p, "canary": canary})
    store.COUNTERS["analyses"] += 1
    return {"seed": fl.seed, "metrics": analyse.metrics(fl), "projected": analyse.metrics(fl, fixed),
            "findings": out, "transient_servers": analyse.transient(fl, fs)}


def explain(fid: str, use_model: bool, simulate_bad: bool, visitor: str = "") -> dict | None:
    fl = fleet()
    f = next((x for x in analyse.findings(fl) if x["id"] == fid), None)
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
