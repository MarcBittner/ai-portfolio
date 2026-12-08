"""One customer outcome, intake to live. Stateless: the caller passes hints, patches and approval; every call
recomputes the whole run, so the same inputs always give the same result and the server enforces the gates."""
from __future__ import annotations

from typing import Any

from . import checks, deploy, facts, gen, plan
from .data import get_customer

STAGES = ["intake", "plan", "implement", "verify", "deploy", "smoke"]


def run(cid: str, hints: list[str] | None = None, patches: list[str] | None = None,
        approved_by: str = "", approved_hash: str = "") -> dict[str, Any]:
    c = get_customer(cid)
    hints, patches = list(hints or []), list(patches or [])
    repo = deploy.apply_patches(c["repo"], patches)
    f = facts.extract(c, repo)
    pl = plan.build(f)
    impl = gen.implement(f, repo, hints, checks.check_dockerfile)
    ver = checks.run(impl["artefacts"], f, repo)
    stuck = impl["stuck"]
    ready = ver["ready"] and not stuck
    tfp = deploy.plan(impl["artefacts"]) if ready else None
    dep: dict[str, Any] = {"status": "waiting", "detail": "waiting for the checklist to pass", "plan": tfp}
    sm = None
    if ready:
        need = f["approval_required"]
        if not need or (approved_by.strip() and approved_hash == tfp["hash"]):
            dep = {"status": "applied", "detail": "applied to the simulated account"
                   + (f" after approval by {approved_by.strip()}" if need else ""), "plan": tfp}
            sm = deploy.smoke(impl["artefacts"], f)
        elif approved_by.strip():
            dep = {"status": "refused", "detail": "refused: the plan changed after it was approved; approve again",
                   "plan": tfp}
        else:
            dep = {"status": "awaiting_approval", "detail": "plan ready, waiting for the customer's approval", "plan": tfp}
    elif approved_by.strip():
        dep["status"] = "refused"
        dep["detail"] = "refused: apply is not offered until every check passes"
    stages = _stages(ready, stuck, ver, dep, sm)
    status = _status(stages, sm)
    return {"customer": {"id": c["id"], "name": c["name"], "tagline": c["tagline"]}, "facts": _public_facts(f),
            "plan": pl, "implement": impl, "verify": ver, "deploy": dep, "smoke": sm, "stages": stages,
            "status": status, "patches": patches, "repo": repo}


def _public_facts(f: dict[str, Any]) -> dict[str, Any]:
    keep = ("region", "min_tasks", "cost_center", "approval_required", "port", "health_path")
    return {k: f[k] for k in keep} | {"stack": f["repo"].get("stack"), "routes": f["repo"]["routes"],
                                       "secret_envs": f["repo"]["secret_envs"]}


def _stages(ready: bool, stuck: Any, ver: dict, dep: dict, sm: Any) -> list[dict[str, str]]:
    def s(key: str, status: str, detail: str) -> dict[str, str]:
        return {"key": key, "status": status, "detail": detail}
    st = [s("intake", "done", "notes and repository read"), s("plan", "done", "tasks and sourced risks"),
          s("implement", "stuck" if stuck else "done", "agent is stuck: needs an engineer's hint" if stuck else "artefacts written")]
    if ver["ready"] and not stuck:
        st.append(s("verify", "done", "all checks passed"))
    else:
        st.append(s("verify", "fail", f"{len(ver['failing'])} check(s) failing: {', '.join(ver['failing'])}"))
    dmap = {"applied": "done", "awaiting_approval": "wait", "waiting": "wait", "refused": "fail"}
    st.append(s("deploy", dmap[dep["status"]], dep["detail"]))
    if sm is None:
        st.append(s("smoke", "wait", "not run yet"))
    else:
        st.append(s("smoke", "done" if sm["ok"] else "fail",
                    "all smoke checks passed" if sm["ok"] else f"failed: {sm['diagnosis']['cause']}"))
    return st


def _status(stages: list[dict], sm: Any) -> str:
    by = {x["key"]: x["status"] for x in stages}
    if by["implement"] == "stuck":
        return "agent stuck"
    if by["verify"] == "fail":
        return "blocked by checks"
    if by["deploy"] == "wait":
        return "needs approval"
    if by["deploy"] == "fail":
        return "apply refused"
    if sm and not sm["ok"]:
        return "live, smoke failed"
    return "live and verified"
