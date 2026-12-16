"""Per-visitor session state and the promote decision. Gates are plain functions; no model is involved."""
from __future__ import annotations

import json
import secrets
from collections import OrderedDict
from functools import lru_cache

from . import engine, fixtures, plan, slo
from .targets import DEPLOY_DIR

MAX_SESSIONS = 200
STAGE_LABELS = {"build_image": "Build image", "scan": "Scan", "terraform_plan": "Terraform plan", "apply_staging": "Apply to staging", "canary": "Canary", "promote": "Promote"}


@lru_cache(maxsize=1)
def terraform_plan() -> dict:
    return json.loads((DEPLOY_DIR / "terraform" / "plan.json").read_text())


@lru_cache(maxsize=1)
def plan_summary() -> dict:
    return plan.summarize(terraform_plan(), fixtures.DEPENDENCIES)


@lru_cache(maxsize=1)
def applied_plan_summary() -> dict:
    return plan.summarize(fixtures.APPLIED_PLAN | {"resource_drift": terraform_plan().get("resource_drift", [])}, fixtures.DEPENDENCIES)


def plan_for(rid: str | None) -> dict:
    order = [r["id"] for r in fixtures.RELEASES]
    if rid in order and order.index(rid) <= order.index(fixtures.INITIAL_LIVE):
        return applied_plan_summary()
    return plan_summary()


@lru_cache(maxsize=64)
def _replay(rid: str, baseline_id: str) -> dict:
    new = fixtures.release(rid)
    base = fixtures.release(baseline_id)
    return engine.replay(fixtures.RUNS, new["build"], base["build"])


class Session:
    def __init__(self) -> None:
        self.live = fixtures.INITIAL_LIVE
        self.history = [{"event": "seed", "release": fixtures.INITIAL_LIVE, "detail": "r-102 is live"}]
        self.attempts: dict[str, dict] = {}
        self.promoted: list[str] = []

    def reset(self) -> None:
        self.__init__()

    def status(self, rid: str) -> str:
        if rid == self.live:
            return "live"
        order = [r["id"] for r in fixtures.RELEASES]
        if rid in self.promoted or order.index(rid) < order.index(fixtures.INITIAL_LIVE):
            return "superseded"
        return "blocked" if rid in self.attempts and not self.attempts[rid]["promoted"] else "candidate"

    def determinism(self, rid: str) -> dict:
        return _replay(rid, self.live)

    def slo(self, rid: str) -> dict:
        return slo.compute(fixtures.release(rid)["slo"])

    def gates(self, rid: str) -> dict:
        d = self.determinism(rid)
        s = self.slo(rid)
        p = plan_summary()
        return {
            "determinism": {"passed": d["passed"], "first_diff": d["first_diff"], "matching": d["matching"], "total": d["total"]},
            "slo": {"passed": s["passed"], "reasons": s["reasons"], "budget_remaining": s["budget_remaining"]},
            "plan": {"passed": p["passed"], "destroys_data": p["destroys_data"]},
        }

    def release_view(self, r: dict) -> dict:
        rid = r["id"]
        status = self.status(rid)
        stages = []
        for key, label in STAGE_LABELS.items():
            state = "ok"
            if key == "promote":
                state = {"live": "ok", "superseded": "ok", "blocked": "blocked", "candidate": "pending"}[status]
            stages.append({"key": key, "label": label, "seconds": r["stages"][key], "state": state})
        return {"id": rid, "version": r["version"], "title": r["title"], "status": status, "stages": stages,
                "total_seconds": sum(r["stages"].values()), "scan": r["scan"], "gates": self.gates(rid) if status in ("candidate", "blocked") else None,
                "build": r["build"]}

    def promote(self, rid: str) -> tuple[int, dict]:
        r = fixtures.release(rid)
        if r is None:
            return 404, {"error": "unknown release"}
        status = self.status(rid)
        if status == "live":
            return 409, {"promoted": False, "blocked": True, "gates": ["already_live"], "message": f"{rid} is already live"}
        if status == "superseded":
            return 409, {"promoted": False, "blocked": True, "gates": ["superseded"], "message": f"{rid} was already superseded by a newer live release"}
        g = self.gates(rid)
        failed = [name for name in ("determinism", "slo", "plan") if not g[name]["passed"]]
        if failed:
            body = {"promoted": False, "blocked": True, "release": rid, "gates": failed, "baseline": self.live}
            if "determinism" in failed:
                fd = g["determinism"]["first_diff"]
                body["first_diff"] = fd
                body["message"] = f"Blocked by the determinism gate: run {fd['run']} first differs at step '{fd['step']}'."
            elif "slo" in failed:
                body["message"] = "Blocked by the SLO gate: " + "; ".join(g["slo"]["reasons"])
            else:
                body["message"] = "Blocked by the plan guard: the plan destroys a data resource."
            if "determinism" in failed and "slo" in failed:
                body["message"] += " The SLO gate also fails: " + "; ".join(g["slo"]["reasons"])
            self.attempts[rid] = {"promoted": False, "gates": failed}
            self.history.append({"event": "blocked", "release": rid, "detail": body["message"]})
            return 409, body
        previous = self.live
        self.live = rid
        self.promoted.append(previous)
        self.attempts[rid] = {"promoted": True, "gates": []}
        self.history.append({"event": "promoted", "release": rid, "detail": f"{rid} replaces {previous}; all gates passed"})
        return 200, {"promoted": True, "blocked": False, "release": rid, "replaced": previous, "message": f"{rid} is live. {previous} is superseded."}


class Store:
    def __init__(self) -> None:
        self.sessions: OrderedDict[str, Session] = OrderedDict()

    def get(self, sid: str | None) -> tuple[str, Session]:
        if sid and sid in self.sessions:
            self.sessions.move_to_end(sid)
            return sid, self.sessions[sid]
        sid = secrets.token_urlsafe(12)
        self.sessions[sid] = Session()
        while len(self.sessions) > MAX_SESSIONS:
            self.sessions.popitem(last=False)
        return sid, self.sessions[sid]


store = Store()
