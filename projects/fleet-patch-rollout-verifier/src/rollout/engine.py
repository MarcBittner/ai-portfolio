"""Code plans, runs and verifies; the model only words the explanation; code verifies the wording."""

import threading

from rollout import analyse, evidence, model, remediate, store, verify, waves
from rollout.fleet import FIXED_VERSION, Fleet, generate

DEMO_SEED = 7
BAD_MODEL_OUTPUT = "Roughly 99 hosts on sv-99 are affected and 7 hours of work remain."

CAUSE = {
    "UNREACHABLE_ACCOUNT": "these hosts could not reach the package repository from their account, "
                           "so the patch was never delivered",
    "RESTART_PENDING": "the patch is installed but the service was not restarted, so the old library is still loaded",
    "FIPS_DRIFT": "after the patch these hosts run with FIPS crypto mode off",
    "STALE_EVIDENCE": "the inventory collector in this region stopped reporting, so their state is unverified",
    "STALE_TEMPLATE": "the golden image for this group still bakes the old version, "
                      "so a replaced or scaled-out host would be vulnerable again",
}
CAUSE_WORD = {
    "UNREACHABLE_ACCOUNT": "repo|endpoint|reach|route|deliver",
    "RESTART_PENDING": "restart|still|old|loaded",
    "FIPS_DRIFT": "FIPS|crypto",
    "STALE_EVIDENCE": "stale|collector|report|unverified",
    "STALE_TEMPLATE": "image|template|replac|vulnerable",
}
_lock = threading.RLock()


def _new() -> dict:
    return {"fleet": generate(DEMO_SEED), "plan": None, "props": {}, "halted": False, "audit": store.new_audit()}


store.FACTORY = _new


class _State:
    def __getitem__(self, k: str):
        return store.current()[k]

    def __setitem__(self, k: str, v) -> None:
        store.current()[k] = v


S = _State()


def reset() -> None:
    store.reset_current()


def fleet() -> Fleet:
    return S["fleet"]


def fleet_view() -> dict:
    fl = fleet()
    rows = []
    wave_of = {hid: w["index"] for w in (S["plan"] or {"waves": []})["waves"] for hid in w["hosts"]}
    for h in fl.hosts:
        rows.append({"id": h.id, "kind": h.kind, "account": h.account, "region": h.region, "group": h.group,
                     "tenant": h.tenant, "in_scope": h.has_component, "before": h.version_before or "n/a",
                     "status": h.status, "running": h.running or h.version_before or "n/a",
                     "fips": h.fips, "age_h": h.age_h,
                     "wave": wave_of.get(h.id)})
    return {"hosts": rows, "advisory": {"component": "openssl", "fixed": FIXED_VERSION,
                                        "summary": "Mandatory security update, high severity"}}


def make_plan(strategy: str) -> dict:
    with _lock:
        if S["plan"] and any(w["status"] != "planned" for w in S["plan"]["waves"]):
            raise ValueError("a rollout is already running; reset the demo to plan again")
        p = waves.build(fleet(), strategy)
        S["plan"] = p
    store.COUNTERS["plans"] += 1
    store.audit("plan", strategy=strategy, waves=len(p["waves"]), blocked=p["blocked"])
    return p


def decide_plan(approve: bool) -> dict:
    with _lock:
        p = S["plan"]
        if not p:
            raise ValueError("no plan yet")
        if p["status"] != "proposed":
            raise ValueError(f"plan is already {p['status']}")
        if approve and p["blocked"]:
            store.COUNTERS["blocked"] += 1
            store.audit("blocked", plan=p["id"], reason=p["reason"])
            raise PermissionError("blast radius: " + p["reason"])
        p["status"] = "approved" if approve else "rejected"
        store.COUNTERS["approvals"] += approve
    store.audit("approve" if approve else "reject", plan=p["id"])
    return p


def run_wave(index: int, bad_patch: bool = False) -> dict:
    with _lock:
        p = S["plan"]
        if not p or p["status"] != "approved":
            raise PermissionError("rollout requires an approved plan")
        if S["halted"]:
            raise PermissionError("rollout is halted; reset the demo")
        w = p["waves"][index]
        if w["status"] != "planned":
            raise ValueError(f"{w['name']} already ran")
        if any(x["status"] == "planned" for x in p["waves"][:index]):
            raise PermissionError("earlier waves must run first")
        res = waves.run_wave(fleet(), w, bad_patch)
        w["status"] = "halted" if res["halt"] else "done"
        w["result"] = res
        S["halted"] = res["halt"]
    store.COUNTERS["waves_run"] += 1
    store.COUNTERS["halts"] += res["halt"]
    store.audit("wave", wave=w["name"], hosts=w["count"], failed=res["failed"], halted=res["halt"], simulated=True)
    return {"wave": w, "plan": p}


def rollout_done() -> bool:
    p = S["plan"]
    return bool(p) and all(w["status"] == "done" for w in p["waves"])


def facts(f: dict) -> str:
    head = f"{f['cause']} on {f['attr']} {f['value']}. "
    ids = ", ".join(f["hosts"][:6])
    return (head + f"{f['count']} of {f['exposed']} hosts affected ({ids}). "
            f"Agents reported the patch applied; verification disagrees on {f['count']} host(s).")


def prompt_facts(f: dict) -> str:
    return f"{facts(f)} Cause established by the analysis: {CAUSE[f['cause']]}."


def template(f: dict) -> str:
    return f"{facts(f)} Likely cause: {CAUSE[f['cause']]}."


def _whole_sentences(text: str) -> str:
    text = " ".join(text.split())
    if text[-1:] in ".!?" or ". " not in text:
        return text
    return text[: text.rindex(". ") + 1]


def verification() -> dict:
    if not rollout_done():
        raise PermissionError("verification runs after every wave has completed")
    fl = fleet()
    fs = analyse.findings(fl)
    out = []
    for f in fs:
        p = S["props"].get(f"p:{f['id']}") or S["props"].setdefault(f"p:{f['id']}", remediate.propose(f, fl))
        cn = None
        if p["blast"]["blocked"]:
            cn = S["props"].setdefault(p["id"] + ":canary", remediate.canary(p, len(fl.in_scope)))
        out.append({**f, "facts": facts(f), "proposal": p, "canary": cn})
    store.COUNTERS["verifies"] += 1
    return {"metrics": analyse.metrics(fl), "findings": out, "isolated": analyse.isolated(fl),
            "transient": analyse.transient(fl)}


def decide(pid: str, approve: bool) -> dict:
    with _lock:
        p = S["props"].get(pid)
        if not p:
            raise LookupError("unknown proposal")
        if p["status"] != "proposed":
            raise ValueError(f"proposal is already {p['status']}")
        if approve and p["blast"]["blocked"]:
            store.COUNTERS["blocked"] += 1
            store.audit("blocked", proposal=pid, reason=p["blast"]["reason"])
            raise PermissionError("blast radius: " + p["blast"]["reason"])
        p["status"] = "approved" if approve else "rejected"
        store.COUNTERS["approvals"] += approve
    store.audit("approve" if approve else "reject", proposal=pid, hosts=p["blast"]["hosts"])
    return p


def apply(pid: str) -> dict:
    with _lock:
        p = S["props"].get(pid)
        if not p:
            raise LookupError("unknown proposal")
        if p["status"] != "approved":
            raise PermissionError(f"apply requires an approved proposal (status is {p['status']})")
        remediate.apply_effect(fleet(), p)
        p["status"] = "applied"
        p["simulated"] = (f"Simulated: {p['action']} on {len(p['scope'])} host(s). "
                          "Nothing was changed on any real system.")
    store.COUNTERS["applies"] += 1
    store.audit("apply", proposal=pid, action=p["action"], hosts=len(p["scope"]), simulated=True)
    return p


def _narrate(text_facts: str, tpl: str, must: str, use_model: bool, simulate_bad: bool, visitor: str,
             max_tokens: int, kind: str) -> dict:
    task = "monthly" if kind == "monthly" else "finding"
    out = {"answer": tpl, "answer_source": "template", "tier": "none", "model_called": False, "verification": None}
    model_text = None
    if simulate_bad:
        model_text, out["tier"] = BAD_MODEL_OUTPUT, "simulated"
    elif use_model:
        out["model_called"] = True
        store.COUNTERS["model_calls"] += 1
        res = model.narrate(model.build_prompt(text_facts, task), visitor, max_tokens=max_tokens)
        if res and "text" in res:
            model_text, out["tier"] = _whole_sentences(res["text"]), res["tier"]
            out["model"], out["tier_label"] = res["model"], res["label"]
        else:
            out["tier"] = "error"
            out["model_error"] = (res or {}).get("error", "no gateway configured")
            store.COUNTERS["model_errors"] += 1
    if model_text is not None:
        v = verify.check(model_text, text_facts, must)
        out["model_text"], out["verification"] = model_text, v
        if v["passed"] and out["tier"] != "offline":
            out["answer"], out["answer_source"] = model_text, "model"
        else:
            store.COUNTERS["verifier_overrides"] += 1
    store.audit(kind, source=out["answer_source"], tier=out["tier"])
    return out


def explain(fid: str, use_model: bool, simulate_bad: bool, visitor: str = "") -> dict | None:
    f = next((x for x in analyse.findings(fleet()) if x["id"] == fid), None)
    if not f:
        return None
    store.COUNTERS["explains"] += 1
    return {"finding": fid, **_narrate(prompt_facts(f), template(f), CAUSE_WORD[f["cause"]], use_model,
                                       simulate_bad, visitor, 70, "explain")}


def monthly(use_model: bool, simulate_bad: bool, visitor: str = "") -> dict:
    fl = fleet()
    f = evidence.monthly_facts(fl)
    return _narrate(f, evidence.monthly_template(fl), r"verif|indicator|POA", use_model, simulate_bad, visitor, 90,
                    "monthly")
